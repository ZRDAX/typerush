BEGIN;
SELECT plan(11);

INSERT INTO public.users (id, username, email, password_hash)
VALUES
    ('33333333-3333-4333-8333-333333333333', 'room_alice', 'room.alice@example.test', 'test'),
    ('44444444-4444-4444-8444-444444444444', 'room_bob', 'room.bob@example.test', 'test'),
    ('55555555-5555-4555-8555-555555555555', 'room_cara', 'room.cara@example.test', 'test'),
    ('66666666-6666-4666-8666-666666666666', 'room_dave', 'room.dave@example.test', 'test');

SET LOCAL ROLE authenticated;
SELECT set_config(
    'request.jwt.claims',
    '{"sub":"33333333-3333-4333-8333-333333333333","role":"authenticated"}',
    true
);
SELECT set_config(
    'test.room_snapshot',
    app_private.room_create('Sala privada de teste', TRUE, 2::SMALLINT)::TEXT,
    true
);
SELECT set_config(
    'test.room_id',
    (current_setting('test.room_snapshot')::JSONB ->> 'id'),
    true
);
SELECT set_config(
    'test.room_code',
    (current_setting('test.room_snapshot')::JSONB ->> 'code'),
    true
);

SELECT is(
    (SELECT count(*)::INTEGER FROM public.rooms WHERE id = current_setting('test.room_id')::UUID),
    1,
    'the host can read the private room they created'
);
SELECT is(
    (current_setting('test.room_snapshot')::JSONB ->> 'member_count')::INTEGER,
    1,
    'the host is inserted as the first room member'
);

SELECT set_config(
    'request.jwt.claims',
    '{"sub":"44444444-4444-4444-8444-444444444444","role":"authenticated"}',
    true
);
SELECT is(
    (SELECT count(*)::INTEGER FROM public.rooms WHERE id = current_setting('test.room_id')::UUID),
    0,
    'a non-member cannot read a private room'
);
SELECT set_config(
    'test.joined_snapshot',
    app_private.room_join(NULL, current_setting('test.room_code'))::TEXT,
    true
);
SELECT is(
    (current_setting('test.joined_snapshot')::JSONB ->> 'member_count')::INTEGER,
    2,
    'a player can join a private room with its code'
);

SELECT set_config(
    'request.jwt.claims',
    '{"sub":"55555555-5555-4555-8555-555555555555","role":"authenticated"}',
    true
);
SELECT throws_ok(
    $$SELECT app_private.room_join(NULL, current_setting('test.room_code'))$$,
    'P0001',
    'room_full',
    'the room rejects a ninth or otherwise over-capacity member'
);

SELECT set_config(
    'request.jwt.claims',
    '{"sub":"33333333-3333-4333-8333-333333333333","role":"authenticated"}',
    true
);
SELECT throws_ok(
    format(
        'SELECT app_private.room_start(%L::UUID)',
        current_setting('test.room_id')
    ),
    'P0001',
    'players_not_ready',
    'the host cannot start before all members are ready'
);

SELECT set_config(
    'request.jwt.claims',
    '{"sub":"44444444-4444-4444-8444-444444444444","role":"authenticated"}',
    true
);
SELECT app_private.room_set_ready(current_setting('test.room_id')::UUID, TRUE);
SELECT set_config(
    'request.jwt.claims',
    '{"sub":"33333333-3333-4333-8333-333333333333","role":"authenticated"}',
    true
);
SELECT app_private.room_set_ready(current_setting('test.room_id')::UUID, TRUE);
SELECT set_config(
    'test.started_room',
    app_private.room_start(current_setting('test.room_id')::UUID)::TEXT,
    true
);
SELECT is(
    current_setting('test.started_room')::JSONB ->> 'status',
    'starting',
    'the host starts the room when all players are ready'
);
SELECT throws_ok(
    format(
        'UPDATE public.rooms SET name = %L WHERE id = %L::UUID',
        'client edit', current_setting('test.room_id')
    ),
    '42501',
    NULL,
    'clients cannot write room records directly'
);

SELECT set_config(
    'request.jwt.claims',
    '{"sub":"55555555-5555-4555-8555-555555555555","role":"authenticated"}',
    true
);
SELECT set_config(
    'test.queue_entry',
    app_private.matchmaking_enqueue(NULL, 2::SMALLINT, 'pt-BR')::TEXT,
    true
);
SELECT is(
    current_setting('test.queue_entry')::JSONB ->> 'status',
    'waiting',
    'the first compatible player waits in the queue'
);
SELECT set_config(
    'request.jwt.claims',
    '{"sub":"66666666-6666-4666-8666-666666666666","role":"authenticated"}',
    true
);
SELECT set_config(
    'test.queue_entry',
    app_private.matchmaking_enqueue(NULL, 2::SMALLINT, 'pt-BR')::TEXT,
    true
);
SELECT is(
    current_setting('test.queue_entry')::JSONB ->> 'status',
    'matched',
    'a compatible second player forms a matchmaking room'
);
SELECT set_config(
    'test.queue_room_id',
    current_setting('test.queue_entry')::JSONB ->> 'room_id',
    true
);
SELECT is(
    (SELECT count(*)::INTEGER FROM public.room_members
     WHERE room_id = current_setting('test.queue_room_id')::UUID),
    2,
    'the matchmaking room contains both matched players'
);

SELECT * FROM finish();
ROLLBACK;
