-- Sala fiel ao mockup:
-- * tipo de texto (frases ou palavras soltas), escolhido pelo anfitrião;
-- * nomes dos jogadores na sala e do anfitrião na lista (o RLS de users só
--   mostra o próprio perfil, então o resumo da sala é montado com
--   SECURITY DEFINER e expõe apenas usuário e nome de exibição);
-- * o anfitrião muda nível, tipo de texto e vagas enquanto a sala espera.
BEGIN;

ALTER TABLE public.rooms
    ADD COLUMN IF NOT EXISTS text_mode VARCHAR(16) NOT NULL DEFAULT 'sentences'
        CHECK (text_mode IN ('sentences', 'words'));

CREATE OR REPLACE FUNCTION private.room_snapshot(p_room_id UUID)
RETURNS JSONB
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT jsonb_build_object(
        'id', room.id,
        'name', room.name,
        'code', room.code,
        'host_user_id', room.host_user_id,
        'host_username', host.username,
        'status', room.status,
        'is_private', room.is_private,
        'max_players', room.max_players,
        'difficulty', room.difficulty,
        'text_mode', room.text_mode,
        'created_at', room.created_at,
        'updated_at', room.updated_at,
        'members', COALESCE((
            SELECT jsonb_agg(
                jsonb_build_object(
                    'user_id', member.user_id,
                    'username', player.username,
                    'display_name', player.display_name,
                    'status', member.status,
                    'is_ready', member.is_ready,
                    'joined_at', member.joined_at,
                    'last_seen_at', member.last_seen_at
                ) ORDER BY member.joined_at, member.user_id
            )
            FROM public.room_members AS member
            LEFT JOIN public.users AS player ON player.id = member.user_id
            WHERE member.room_id = room.id
        ), '[]'::JSONB),
        'member_count', (
            SELECT count(*)::INTEGER
            FROM public.room_members AS member
            WHERE member.room_id = room.id
        )
    )
    FROM public.rooms AS room
    LEFT JOIN public.users AS host ON host.id = room.host_user_id
    WHERE room.id = p_room_id
      AND (SELECT auth.uid()) IS NOT NULL
      AND private.can_view_room(room.id);
$$;

-- Criar sala também recebe o tipo de texto (com padrão, chamadas antigas seguem valendo).
DROP FUNCTION IF EXISTS app_private.room_create(TEXT, BOOLEAN, SMALLINT, TEXT);

CREATE OR REPLACE FUNCTION app_private.room_create(
    p_name TEXT,
    p_is_private BOOLEAN,
    p_max_players SMALLINT,
    p_difficulty TEXT DEFAULT 'medium',
    p_text_mode TEXT DEFAULT 'sentences'
)
RETURNS JSONB
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
    v_code TEXT;
    v_room public.rooms%ROWTYPE;
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    IF p_name IS NULL OR length(trim(p_name)) NOT BETWEEN 1 AND 60 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_room_name';
    END IF;
    IF p_max_players IS NULL OR p_max_players NOT BETWEEN 2 AND 8 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_max_players';
    END IF;
    IF p_difficulty IS NULL OR p_difficulty NOT IN ('easy', 'medium', 'hard') THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_difficulty';
    END IF;
    IF p_text_mode IS NULL OR p_text_mode NOT IN ('sentences', 'words') THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_text_mode';
    END IF;

    IF p_is_private THEN
        LOOP
            v_code := upper(substr(encode(extensions.gen_random_bytes(8), 'hex'), 1, 8));
            EXIT WHEN NOT EXISTS (
                SELECT 1 FROM public.rooms AS existing_room WHERE existing_room.code = v_code
            );
        END LOOP;
    END IF;

    INSERT INTO public.rooms (
        name, code, host_user_id, is_private, max_players, difficulty, text_mode
    )
    VALUES (
        trim(p_name), v_code, v_user, p_is_private, p_max_players,
        p_difficulty::public.text_difficulty, p_text_mode
    )
    RETURNING * INTO v_room;

    INSERT INTO public.room_members (room_id, user_id)
    VALUES (v_room.id, v_user);

    RETURN private.room_snapshot(v_room.id);
END;
$$;

-- Uma sala que o jogador pode ver (pública esperando, ou da qual participa).
CREATE OR REPLACE FUNCTION app_private.room_get(p_room_id UUID)
RETURNS JSONB
LANGUAGE PLPGSQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_room JSONB;
BEGIN
    IF (SELECT auth.uid()) IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    v_room := private.room_snapshot(p_room_id);
    IF v_room IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_not_found';
    END IF;
    RETURN v_room;
END;
$$;

-- Salas públicas esperando jogadores, mais recentes primeiro.
CREATE OR REPLACE FUNCTION app_private.room_list()
RETURNS JSONB
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT COALESCE(jsonb_agg(private.room_snapshot(listed.id) ORDER BY listed.created_at DESC), '[]'::JSONB)
    FROM (
        SELECT room.id, room.created_at
        FROM public.rooms AS room
        WHERE room.is_private = FALSE
          AND room.status = 'waiting'
          AND (SELECT auth.uid()) IS NOT NULL
        ORDER BY room.created_at DESC
        LIMIT 50
    ) AS listed;
$$;

-- Configurações da corrida: só o anfitrião, só antes de começar.
-- Parâmetros nulos mantêm o valor atual.
CREATE OR REPLACE FUNCTION app_private.room_update_settings(
    p_room_id UUID,
    p_difficulty TEXT DEFAULT NULL,
    p_text_mode TEXT DEFAULT NULL,
    p_max_players SMALLINT DEFAULT NULL
)
RETURNS JSONB
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
    v_room public.rooms%ROWTYPE;
    v_count INTEGER;
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    SELECT * INTO v_room FROM public.rooms AS room WHERE room.id = p_room_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_not_found';
    END IF;
    IF v_room.host_user_id <> v_user THEN
        RAISE EXCEPTION USING ERRCODE = '42501', MESSAGE = 'host_required';
    END IF;
    IF v_room.status <> 'waiting' THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'room_not_waiting';
    END IF;
    IF p_difficulty IS NOT NULL AND p_difficulty NOT IN ('easy', 'medium', 'hard') THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_difficulty';
    END IF;
    IF p_text_mode IS NOT NULL AND p_text_mode NOT IN ('sentences', 'words') THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_text_mode';
    END IF;
    IF p_max_players IS NOT NULL THEN
        IF p_max_players NOT BETWEEN 2 AND 8 THEN
            RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_max_players';
        END IF;
        SELECT count(*) INTO v_count FROM public.room_members AS member WHERE member.room_id = p_room_id;
        IF p_max_players < v_count THEN
            RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'max_players_below_members';
        END IF;
    END IF;

    UPDATE public.rooms
    SET difficulty = COALESCE(p_difficulty::public.text_difficulty, difficulty),
        text_mode = COALESCE(p_text_mode, text_mode),
        max_players = COALESCE(p_max_players, max_players),
        updated_at = NOW()
    WHERE id = p_room_id;

    RETURN private.room_snapshot(p_room_id);
END;
$$;

REVOKE ALL ON FUNCTION app_private.room_create(TEXT, BOOLEAN, SMALLINT, TEXT, TEXT)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_get(UUID) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_list() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_update_settings(UUID, TEXT, TEXT, SMALLINT)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_create(TEXT, BOOLEAN, SMALLINT, TEXT, TEXT)
    TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_get(UUID) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_list() TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_update_settings(UUID, TEXT, TEXT, SMALLINT)
    TO authenticated;

NOTIFY pgrst, 'reload schema';

COMMIT;
