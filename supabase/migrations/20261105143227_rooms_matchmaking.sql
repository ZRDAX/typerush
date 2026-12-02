-- Phase 4: public/private rooms and an atomic, rating-aware queue.
-- All mutation entry points are narrowly granted RPCs with explicit auth.uid checks.
BEGIN;

CREATE SCHEMA IF NOT EXISTS private;
CREATE SCHEMA IF NOT EXISTS app_private;
REVOKE ALL ON SCHEMA private FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA private TO authenticated;
REVOKE ALL ON SCHEMA app_private FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA app_private TO authenticated;

CREATE TABLE public.rooms (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(60) NOT NULL,
    code VARCHAR(8) UNIQUE,
    host_user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    status VARCHAR(16) NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'starting', 'in_game', 'closed')),
    is_private BOOLEAN NOT NULL DEFAULT FALSE,
    max_players SMALLINT NOT NULL DEFAULT 8 CHECK (max_players BETWEEN 2 AND 8),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (length(trim(name)) > 0),
    CHECK ((is_private AND code IS NOT NULL) OR (NOT is_private AND code IS NULL))
);

CREATE TABLE public.room_members (
    room_id UUID NOT NULL REFERENCES public.rooms(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    status VARCHAR(16) NOT NULL DEFAULT 'joined'
        CHECK (status IN ('joined', 'disconnected')),
    is_ready BOOLEAN NOT NULL DEFAULT FALSE,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (room_id, user_id)
);

CREATE TABLE public.matchmaking_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    season_id UUID REFERENCES public.seasons(id) ON DELETE SET NULL,
    rating INTEGER NOT NULL CHECK (rating >= 0),
    status VARCHAR(16) NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'matched', 'cancelled')),
    preferred_players SMALLINT NOT NULL CHECK (preferred_players BETWEEN 2 AND 8),
    language VARCHAR(10) NOT NULL DEFAULT 'pt-BR',
    room_id UUID REFERENCES public.rooms(id) ON DELETE SET NULL,
    queued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    matched_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    CHECK (status <> 'waiting' OR room_id IS NULL)
);

CREATE UNIQUE INDEX matchmaking_one_waiting_per_user
    ON public.matchmaking_queue (user_id)
    WHERE status = 'waiting';
CREATE INDEX matchmaking_waiting_group_lookup
    ON public.matchmaking_queue (language, season_id, preferred_players, queued_at)
    WHERE status = 'waiting';
CREATE INDEX matchmaking_queue_room_id_idx
    ON public.matchmaking_queue (room_id)
    WHERE room_id IS NOT NULL;
CREATE INDEX matchmaking_queue_user_history_idx
    ON public.matchmaking_queue (user_id, queued_at DESC);
CREATE INDEX room_members_user_id_idx ON public.room_members (user_id, joined_at DESC);
CREATE INDEX rooms_host_user_id_idx ON public.rooms (host_user_id);
CREATE INDEX rooms_public_waiting_idx
    ON public.rooms (created_at DESC)
    WHERE status = 'waiting' AND is_private = FALSE;

ALTER TABLE public.rooms ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.room_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.matchmaking_queue ENABLE ROW LEVEL SECURITY;

GRANT SELECT ON public.rooms, public.room_members, public.matchmaking_queue TO authenticated;

CREATE FUNCTION private.is_room_member(p_room_id UUID)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.room_members AS member
        WHERE member.room_id = p_room_id
          AND member.user_id = (SELECT auth.uid())
    );
$$;

CREATE FUNCTION private.can_view_room(p_room_id UUID)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.rooms AS room
        WHERE room.id = p_room_id
          AND (
              (room.is_private = FALSE AND room.status = 'waiting')
              OR room.host_user_id = (SELECT auth.uid())
              OR private.is_room_member(room.id)
          )
    );
$$;

CREATE FUNCTION private.room_snapshot(p_room_id UUID)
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

REVOKE ALL ON FUNCTION private.is_room_member(UUID) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION private.can_view_room(UUID) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION private.room_snapshot(UUID) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION private.is_room_member(UUID) TO authenticated;
GRANT EXECUTE ON FUNCTION private.can_view_room(UUID) TO authenticated;
GRANT EXECUTE ON FUNCTION private.room_snapshot(UUID) TO authenticated;

CREATE POLICY rooms_select_visible ON public.rooms
    FOR SELECT TO authenticated
    USING (private.can_view_room(id));
CREATE POLICY room_members_select_visible ON public.room_members
    FOR SELECT TO authenticated
    USING (private.can_view_room(room_id));
CREATE POLICY matchmaking_queue_select_self ON public.matchmaking_queue
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = user_id);

CREATE FUNCTION app_private.room_create(
    p_name TEXT,
    p_is_private BOOLEAN,
    p_max_players SMALLINT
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

    IF p_is_private THEN
        LOOP
            v_code := upper(substr(encode(extensions.gen_random_bytes(8), 'hex'), 1, 8));
            EXIT WHEN NOT EXISTS (
                SELECT 1 FROM public.rooms AS existing_room WHERE existing_room.code = v_code
            );
        END LOOP;
    END IF;

    INSERT INTO public.rooms (name, code, host_user_id, is_private, max_players)
    VALUES (trim(p_name), v_code, v_user, p_is_private, p_max_players)
    RETURNING * INTO v_room;

    INSERT INTO public.room_members (room_id, user_id)
    VALUES (v_room.id, v_user);

    RETURN private.room_snapshot(v_room.id);
END;
$$;

CREATE FUNCTION app_private.room_join(p_room_id UUID, p_code TEXT)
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
    IF (p_room_id IS NULL) = (p_code IS NULL) THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'provide_room_id_or_code';
    END IF;

    SELECT * INTO v_room
    FROM public.rooms AS room
    WHERE (p_room_id IS NOT NULL AND room.id = p_room_id)
       OR (p_code IS NOT NULL AND upper(room.code) = upper(trim(p_code)))
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_not_found';
    END IF;
    IF v_room.status <> 'waiting' THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'room_not_waiting';
    END IF;
    IF v_room.is_private AND (p_code IS NULL OR upper(trim(p_code)) <> v_room.code) THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'private_room_requires_code';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.room_members AS member
        WHERE member.room_id = v_room.id AND member.user_id = v_user
    ) THEN
        RETURN private.room_snapshot(v_room.id);
    END IF;

    SELECT count(*)::INTEGER INTO v_count
    FROM public.room_members AS member WHERE member.room_id = v_room.id;
    IF v_count >= v_room.max_players THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'room_full';
    END IF;

    INSERT INTO public.room_members (room_id, user_id)
    VALUES (v_room.id, v_user);
    UPDATE public.rooms SET updated_at = NOW() WHERE id = v_room.id;
    RETURN private.room_snapshot(v_room.id);
END;
$$;

CREATE FUNCTION app_private.room_leave(p_room_id UUID)
RETURNS BOOLEAN
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
    v_room public.rooms%ROWTYPE;
    v_next_host UUID;
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    SELECT * INTO v_room FROM public.rooms AS room WHERE room.id = p_room_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_not_found';
    END IF;
    DELETE FROM public.room_members WHERE room_id = p_room_id AND user_id = v_user;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_membership_not_found';
    END IF;

    IF v_room.host_user_id = v_user THEN
        SELECT user_id INTO v_next_host
        FROM public.room_members
        WHERE room_id = p_room_id
        ORDER BY joined_at, user_id
        LIMIT 1
        FOR UPDATE;
        IF v_next_host IS NULL THEN
            UPDATE public.rooms SET status = 'closed', updated_at = NOW() WHERE id = p_room_id;
        ELSE
            UPDATE public.rooms
            SET host_user_id = v_next_host, updated_at = NOW()
            WHERE id = p_room_id;
        END IF;
    ELSE
        UPDATE public.rooms SET updated_at = NOW() WHERE id = p_room_id;
    END IF;
    RETURN TRUE;
END;
$$;

CREATE FUNCTION app_private.room_set_ready(p_room_id UUID, p_is_ready BOOLEAN)
RETURNS JSONB
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    UPDATE public.room_members AS member
    SET is_ready = p_is_ready, last_seen_at = NOW()
    FROM public.rooms AS room
    WHERE member.room_id = p_room_id
      AND member.user_id = v_user
      AND member.room_id = room.id
      AND room.status = 'waiting';
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_or_membership_not_found';
    END IF;
    UPDATE public.rooms SET updated_at = NOW() WHERE id = p_room_id;
    RETURN private.room_snapshot(p_room_id);
END;
$$;

CREATE FUNCTION app_private.room_start(p_room_id UUID)
RETURNS JSONB
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
    v_room public.rooms%ROWTYPE;
    v_count INTEGER;
    v_unready INTEGER;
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
    SELECT count(*)::INTEGER, count(*) FILTER (WHERE NOT is_ready)::INTEGER
    INTO v_count, v_unready
    FROM public.room_members WHERE room_id = p_room_id;
    IF v_count < 2 THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'room_requires_two_players';
    END IF;
    IF v_unready > 0 THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'players_not_ready';
    END IF;
    UPDATE public.rooms SET status = 'starting', updated_at = NOW() WHERE id = p_room_id;
    RETURN private.room_snapshot(p_room_id);
END;
$$;

CREATE FUNCTION app_private.room_close(p_room_id UUID)
RETURNS BOOLEAN
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
    v_room public.rooms%ROWTYPE;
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
    UPDATE public.rooms SET status = 'closed', updated_at = NOW() WHERE id = p_room_id;
    RETURN TRUE;
END;
$$;

CREATE FUNCTION app_private.matchmaking_enqueue(
    p_season_id UUID,
    p_preferred_players SMALLINT,
    p_language TEXT
)
RETURNS JSONB
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
    v_rating INTEGER;
    v_entry public.matchmaking_queue%ROWTYPE;
    v_oldest TIMESTAMPTZ;
    v_tolerance INTEGER;
    v_users UUID[];
    v_group_size INTEGER;
    v_room public.rooms%ROWTYPE;
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    IF p_preferred_players IS NULL OR p_preferred_players NOT BETWEEN 2 AND 8 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_preferred_players';
    END IF;
    IF p_language IS NULL OR length(trim(p_language)) NOT BETWEEN 2 AND 10 THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'invalid_language';
    END IF;
    IF p_season_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM public.seasons WHERE id = p_season_id AND is_active
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'season_not_active';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.room_members AS member
        JOIN public.rooms AS room ON room.id = member.room_id
        WHERE member.user_id = v_user AND room.status IN ('waiting', 'starting', 'in_game')
    ) THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'already_in_active_room';
    END IF;

    SELECT rating INTO v_rating FROM public.player_ratings WHERE user_id = v_user;
    v_rating := COALESCE(v_rating, 1000);
    INSERT INTO public.matchmaking_queue (
        user_id, season_id, rating, preferred_players, language
    )
    VALUES (v_user, p_season_id, v_rating, p_preferred_players, trim(p_language))
    ON CONFLICT (user_id) WHERE status = 'waiting' DO NOTHING;

    SELECT * INTO v_entry
    FROM public.matchmaking_queue
    WHERE user_id = v_user AND status = 'waiting'
    ORDER BY queued_at DESC
    LIMIT 1
    FOR UPDATE;

    IF NOT FOUND THEN
        SELECT * INTO v_entry
        FROM public.matchmaking_queue
        WHERE user_id = v_user
        ORDER BY queued_at DESC
        LIMIT 1;
        RETURN to_jsonb(v_entry);
    END IF;

    SELECT min(queued_at) INTO v_oldest
    FROM public.matchmaking_queue
    WHERE status = 'waiting'
      AND language = v_entry.language
      AND season_id IS NOT DISTINCT FROM v_entry.season_id
      AND preferred_players = v_entry.preferred_players;
    v_tolerance := LEAST(
        2000,
        100 + GREATEST(0, floor(extract(epoch FROM (clock_timestamp() - v_oldest)) / 15)::INTEGER) * 50
    );

    SELECT array_agg(candidate.user_id ORDER BY candidate.queued_at, candidate.user_id)
    INTO v_users
    FROM (
        SELECT queue_entry.user_id, queue_entry.queued_at
        FROM public.matchmaking_queue AS queue_entry
        WHERE queue_entry.status = 'waiting'
          AND queue_entry.language = v_entry.language
          AND queue_entry.season_id IS NOT DISTINCT FROM v_entry.season_id
          AND queue_entry.preferred_players = v_entry.preferred_players
          AND abs(queue_entry.rating - v_entry.rating) <= v_tolerance
        ORDER BY queue_entry.queued_at, queue_entry.user_id
        LIMIT v_entry.preferred_players
        FOR UPDATE SKIP LOCKED
    ) AS candidate;
    v_group_size := COALESCE(array_length(v_users, 1), 0);

    IF v_group_size >= 2 THEN
        INSERT INTO public.rooms (name, host_user_id, status, is_private, max_players)
        VALUES ('Partida pública', v_users[1], 'waiting', FALSE, v_group_size)
        RETURNING * INTO v_room;

        INSERT INTO public.room_members (room_id, user_id, is_ready)
        SELECT v_room.id, queued_user.user_id, TRUE
        FROM unnest(v_users) AS queued_user(user_id);

        UPDATE public.matchmaking_queue
        SET status = 'matched', room_id = v_room.id, matched_at = NOW()
        WHERE user_id = ANY(v_users) AND status = 'waiting';
    END IF;

    SELECT * INTO v_entry
    FROM public.matchmaking_queue
    WHERE user_id = v_user AND status IN ('waiting', 'matched')
    ORDER BY queued_at DESC
    LIMIT 1;
    RETURN to_jsonb(v_entry);
END;
$$;

CREATE FUNCTION app_private.matchmaking_cancel()
RETURNS BOOLEAN
LANGUAGE PLPGSQL
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := (SELECT auth.uid());
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION USING ERRCODE = '28000', MESSAGE = 'authentication_required';
    END IF;
    UPDATE public.matchmaking_queue
    SET status = 'cancelled', cancelled_at = NOW()
    WHERE user_id = v_user AND status = 'waiting';
    RETURN FOUND;
END;
$$;

REVOKE ALL ON FUNCTION app_private.room_create(TEXT, BOOLEAN, SMALLINT)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_join(UUID, TEXT)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_leave(UUID)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_set_ready(UUID, BOOLEAN)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_start(UUID)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.room_close(UUID)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.matchmaking_enqueue(UUID, SMALLINT, TEXT)
    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION app_private.matchmaking_cancel()
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_create(TEXT, BOOLEAN, SMALLINT) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_join(UUID, TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_leave(UUID) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_set_ready(UUID, BOOLEAN) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_start(UUID) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.room_close(UUID) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.matchmaking_enqueue(UUID, SMALLINT, TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION app_private.matchmaking_cancel() TO authenticated;

COMMIT;
