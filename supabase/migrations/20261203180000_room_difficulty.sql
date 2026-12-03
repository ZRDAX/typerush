-- Nível do texto escolhido pelo anfitrião ao criar a sala.
-- Salas antigas e as criadas pela fila de partidas ficam no nível intermediário.
BEGIN;

ALTER TABLE public.rooms
    ADD COLUMN IF NOT EXISTS difficulty public.text_difficulty NOT NULL DEFAULT 'medium';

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
        'status', room.status,
        'is_private', room.is_private,
        'max_players', room.max_players,
        'difficulty', room.difficulty,
        'created_at', room.created_at,
        'updated_at', room.updated_at,
        'members', COALESCE((
            SELECT jsonb_agg(
                jsonb_build_object(
                    'user_id', member.user_id,
                    'status', member.status,
                    'is_ready', member.is_ready,
                    'joined_at', member.joined_at,
                    'last_seen_at', member.last_seen_at
                ) ORDER BY member.joined_at, member.user_id
            )
            FROM public.room_members AS member
            WHERE member.room_id = room.id
        ), '[]'::JSONB),
        'member_count', (
            SELECT count(*)::INTEGER
            FROM public.room_members AS member
            WHERE member.room_id = room.id
        )
    )
    FROM public.rooms AS room
    WHERE room.id = p_room_id
      AND (SELECT auth.uid()) IS NOT NULL
      AND private.can_view_room(room.id);
$$;

-- Troca a versão de 3 parâmetros por uma com o nível. Como p_difficulty tem
-- valor padrão, quem ainda chama sem ele continua funcionando.
DROP FUNCTION IF EXISTS app_private.room_create(TEXT, BOOLEAN, SMALLINT);

CREATE OR REPLACE FUNCTION app_private.room_create(
    p_name TEXT,
    p_is_private BOOLEAN,
    p_max_players SMALLINT,
    p_difficulty TEXT DEFAULT 'medium'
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

    IF p_is_private THEN
        LOOP
            v_code := upper(substr(encode(extensions.gen_random_bytes(8), 'hex'), 1, 8));
            EXIT WHEN NOT EXISTS (
                SELECT 1 FROM public.rooms AS existing_room WHERE existing_room.code = v_code
            );
        END LOOP;
    END IF;

    INSERT INTO public.rooms (name, code, host_user_id, is_private, max_players, difficulty)
    VALUES (
        trim(p_name), v_code, v_user, p_is_private, p_max_players,
        p_difficulty::public.text_difficulty
    )
    RETURNING * INTO v_room;

    INSERT INTO public.room_members (room_id, user_id)
    VALUES (v_room.id, v_user);

    RETURN private.room_snapshot(v_room.id);
END;
$$;

REVOKE ALL ON FUNCTION app_private.room_create(TEXT, BOOLEAN, SMALLINT, TEXT)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_create(TEXT, BOOLEAN, SMALLINT, TEXT) TO authenticated;

NOTIFY pgrst, 'reload schema';

COMMIT;
