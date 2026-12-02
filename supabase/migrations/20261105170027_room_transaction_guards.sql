BEGIN;

CREATE OR REPLACE FUNCTION app_private.room_join(p_room_id UUID, p_code TEXT)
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
    IF EXISTS (
        SELECT 1 FROM public.matchmaking_queue AS queue_entry
        WHERE queue_entry.user_id = v_user AND queue_entry.status = 'waiting'
    ) THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'already_in_matchmaking_queue';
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

CREATE OR REPLACE FUNCTION app_private.room_set_ready(p_room_id UUID, p_is_ready BOOLEAN)
RETURNS JSONB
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
    IF v_room.status <> 'waiting' THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'room_not_waiting';
    END IF;
    UPDATE public.room_members AS member
    SET is_ready = p_is_ready, last_seen_at = NOW()
    WHERE member.room_id = p_room_id AND member.user_id = v_user;
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'room_membership_not_found';
    END IF;
    UPDATE public.rooms SET updated_at = NOW() WHERE id = p_room_id;
    RETURN private.room_snapshot(p_room_id);
END;
$$;

CREATE OR REPLACE FUNCTION app_private.room_leave(p_room_id UUID)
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
    IF v_room.status <> 'waiting' THEN
        RAISE EXCEPTION USING ERRCODE = 'P0001', MESSAGE = 'room_not_waiting';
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

COMMIT;
