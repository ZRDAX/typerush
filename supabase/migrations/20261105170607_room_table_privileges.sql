BEGIN;

REVOKE ALL ON TABLE
    public.rooms,
    public.room_members,
    public.matchmaking_queue
FROM anon, authenticated;

GRANT SELECT ON TABLE
    public.rooms,
    public.room_members,
    public.matchmaking_queue
TO authenticated;

COMMIT;
