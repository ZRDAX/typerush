BEGIN;
SELECT plan(5);

INSERT INTO public.users (id, username, email, password_hash)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'rls_alice', 'alice@example.test', 'legacy'),
    ('22222222-2222-4222-8222-222222222222', 'rls_bob', 'bob@example.test', 'legacy');

SET LOCAL ROLE authenticated;
SELECT set_config(
    'request.jwt.claims',
    '{"sub":"11111111-1111-4111-8111-111111111111","role":"authenticated","email":"alice@example.test"}',
    true
);

SELECT is(
    (SELECT count(*)::integer FROM public.users),
    1,
    'a user can read only their own profile'
);
SELECT is(
    (SELECT count(*)::integer FROM public.user_settings),
    1,
    'a user can read their own settings'
);
SELECT is(
    (SELECT count(*)::integer FROM public.user_settings WHERE user_id = '22222222-2222-4222-8222-222222222222'),
    0,
    'a user cannot read another user settings'
);

UPDATE public.user_settings SET theme = 'light'
WHERE user_id = '11111111-1111-4111-8111-111111111111';
SELECT is(
    (SELECT theme FROM public.user_settings WHERE user_id = '11111111-1111-4111-8111-111111111111'),
    'light',
    'a user can update their own settings'
);

SELECT throws_ok(
    $$UPDATE public.player_ratings SET rating = 999 WHERE user_id = '11111111-1111-4111-8111-111111111111'$$,
    '42501',
    NULL,
    'clients cannot write competitive ratings'
);

SELECT * FROM finish();
ROLLBACK;
