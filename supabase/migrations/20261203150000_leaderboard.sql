-- Ranking dos treinos solo.
-- RLS deixa cada jogador ver só os próprios treinos; esta função devolve apenas
-- o resumo público de cada jogador (nome, melhor WPM, médias e quantidade),
-- nunca os treinos individuais. A linha de quem chama vem sempre junto,
-- mesmo fora do top, para a tela mostrar "você" fixo no fim da lista.
BEGIN;

CREATE OR REPLACE FUNCTION app_private.leaderboard(
    p_period TEXT DEFAULT 'all',
    p_difficulty TEXT DEFAULT NULL,
    p_limit INTEGER DEFAULT 50
)
RETURNS TABLE (
    rank BIGINT,
    username TEXT,
    display_name TEXT,
    best_wpm NUMERIC,
    avg_wpm NUMERIC,
    avg_accuracy NUMERIC,
    sessions BIGINT,
    is_self BOOLEAN
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    WITH filtered AS (
        SELECT s.user_id, s.net_wpm, s.accuracy
        FROM public.solo_sessions AS s
        WHERE (p_difficulty IS NULL OR s.difficulty::TEXT = p_difficulty)
          AND CASE p_period
                WHEN 'day' THEN s.created_at >= NOW() - INTERVAL '1 day'
                WHEN 'week' THEN s.created_at >= NOW() - INTERVAL '7 days'
                ELSE TRUE
              END
    ),
    per_player AS (
        SELECT
            f.user_id,
            MAX(f.net_wpm) AS best_wpm,
            ROUND(AVG(f.net_wpm), 1) AS avg_wpm,
            ROUND(AVG(f.accuracy), 1) AS avg_accuracy,
            COUNT(*) AS sessions
        FROM filtered AS f
        GROUP BY f.user_id
    ),
    ranked AS (
        SELECT
            RANK() OVER (ORDER BY p.best_wpm DESC, p.avg_accuracy DESC) AS rank,
            u.username::TEXT AS username,
            u.display_name::TEXT AS display_name,
            p.best_wpm,
            p.avg_wpm,
            p.avg_accuracy,
            p.sessions,
            p.user_id = (SELECT auth.uid()) AS is_self
        FROM per_player AS p
        JOIN public.users AS u ON u.id = p.user_id AND u.is_active
    )
    SELECT r.rank, r.username, r.display_name, r.best_wpm, r.avg_wpm,
           r.avg_accuracy, r.sessions, r.is_self
    FROM ranked AS r
    WHERE r.rank <= GREATEST(1, LEAST(p_limit, 100)) OR r.is_self
    ORDER BY r.rank, r.username;
$$;

REVOKE ALL ON FUNCTION app_private.leaderboard(TEXT, TEXT, INTEGER) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION app_private.leaderboard(TEXT, TEXT, INTEGER) TO authenticated;

COMMIT;
