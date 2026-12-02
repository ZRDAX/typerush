-- TypeRush database schema
-- Target: PostgreSQL 15+
-- Source of truth: previously defined TypeRush relational model.
BEGIN;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TYPE match_mode AS ENUM ('solo', 'public', 'private');
CREATE TYPE match_status AS ENUM ('waiting', 'countdown', 'in_progress', 'under_review', 'completed', 'cancelled', 'disconnected');
CREATE TYPE text_difficulty AS ENUM ('easy', 'medium', 'hard');
CREATE TYPE caret_style AS ENUM ('line', 'block', 'underline');
CREATE TYPE live_stats_mode AS ENUM ('off', 'minimal', 'full');
CREATE TYPE challenge_status AS ENUM ('in_progress', 'completed', 'claimed');
CREATE TABLE users (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 username VARCHAR(30) NOT NULL UNIQUE,
 email VARCHAR(254) NOT NULL UNIQUE,
 password_hash TEXT NOT NULL,
 display_name VARCHAR(60),
 avatar_url TEXT,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 is_active BOOLEAN NOT NULL DEFAULT TRUE,
 CONSTRAINT username_not_blank CHECK (length(trim(username)) > 0),
 CONSTRAINT email_not_blank CHECK (length(trim(email)) > 0)
);
CREATE TABLE auth_identities (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 provider VARCHAR(30) NOT NULL,
 provider_subject TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 UNIQUE (provider, provider_subject),
 UNIQUE (user_id, provider)
);
CREATE TABLE user_settings (
 user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 caret caret_style NOT NULL DEFAULT 'line',
 text_size VARCHAR(2) NOT NULL DEFAULT 'M' CHECK (text_size IN ('S', 'M', 'L', 'XL')),
 live_stats live_stats_mode NOT NULL DEFAULT 'full',
 stop_on_error BOOLEAN NOT NULL DEFAULT FALSE,
 smooth_caret BOOLEAN NOT NULL DEFAULT TRUE,
 keystroke_sounds BOOLEAN NOT NULL DEFAULT TRUE,
 theme VARCHAR(20) NOT NULL DEFAULT 'dark' CHECK (theme IN ('dark', 'light', 'system')),
 keyboard_layout VARCHAR(30) NOT NULL DEFAULT 'default',
 language VARCHAR(10) NOT NULL DEFAULT 'en',
 privacy_settings JSONB NOT NULL DEFAULT '{}'::jsonb,
 updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE typing_texts (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 title VARCHAR(120),
 content TEXT NOT NULL,
 language VARCHAR(10) NOT NULL DEFAULT 'en',
 difficulty text_difficulty NOT NULL DEFAULT 'medium',
 is_active BOOLEAN NOT NULL DEFAULT TRUE,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 CONSTRAINT typing_text_content_not_blank CHECK (length(trim(content)) > 0)
);
CREATE TABLE seasons (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 name VARCHAR(100) NOT NULL UNIQUE,
 starts_at TIMESTAMPTZ NOT NULL,
 ends_at TIMESTAMPTZ NOT NULL,
 is_active BOOLEAN NOT NULL DEFAULT FALSE,
 CHECK (ends_at > starts_at)
);
CREATE TABLE matches (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 room_code VARCHAR(12) UNIQUE,
 mode match_mode NOT NULL,
 status match_status NOT NULL DEFAULT 'waiting',
 typing_text_id UUID REFERENCES typing_texts(id) ON DELETE SET NULL,
 season_id UUID REFERENCES seasons(id) ON DELETE SET NULL,
 language VARCHAR(10) NOT NULL DEFAULT 'en',
 difficulty text_difficulty NOT NULL DEFAULT 'medium',
 duration_seconds SMALLINT,
 max_players SMALLINT NOT NULL DEFAULT 5 CHECK (max_players BETWEEN 1 AND 32),
 created_by UUID REFERENCES users(id) ON DELETE SET NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 scheduled_start_at TIMESTAMPTZ,
 started_at TIMESTAMPTZ,
 ended_at TIMESTAMPTZ,
 created_source VARCHAR(20) NOT NULL DEFAULT 'web',
 CHECK (duration_seconds IS NULL OR duration_seconds IN (15, 30, 60, 120)),
 CHECK (ended_at IS NULL OR started_at IS NULL OR ended_at >= started_at),
 CHECK ((mode = 'private' AND room_code IS NOT NULL) OR mode <> 'private')
);
CREATE TABLE match_participants (
 match_id UUID NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
 user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
 joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 ready_at TIMESTAMPTZ,
 placement SMALLINT CHECK (placement IS NULL OR placement > 0),
 wpm NUMERIC(7,2) CHECK (wpm IS NULL OR wpm >= 0),
 raw_wpm NUMERIC(7,2) CHECK (raw_wpm IS NULL OR raw_wpm >= 0),
 accuracy NUMERIC(5,2) CHECK (accuracy IS NULL OR accuracy BETWEEN 0 AND 100),
 errors INTEGER NOT NULL DEFAULT 0 CHECK (errors >= 0),
 characters_typed INTEGER NOT NULL DEFAULT 0 CHECK (characters_typed >= 0),
 finish_time_ms INTEGER CHECK (finish_time_ms IS NULL OR finish_time_ms >= 0),
 xp_earned INTEGER NOT NULL DEFAULT 0 CHECK (xp_earned >= 0),
 rating_before INTEGER,
 rating_after INTEGER,
 rating_delta INTEGER,
 is_winner BOOLEAN NOT NULL DEFAULT FALSE,
 result_validated BOOLEAN NOT NULL DEFAULT FALSE,
 validation_status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (validation_status IN ('pending', 'valid', 'under_review', 'rejected')),
 finished_at TIMESTAMPTZ,
 PRIMARY KEY (match_id, user_id)
);
CREATE TABLE player_ratings (
 user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 rating INTEGER NOT NULL DEFAULT 1000 CHECK (rating >= 0),
 peak_rating INTEGER NOT NULL DEFAULT 1000 CHECK (peak_rating >= 0),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE rating_history (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 match_id UUID NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
 rating_before INTEGER NOT NULL,
 rating_after INTEGER NOT NULL,
 rating_delta INTEGER NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 UNIQUE (user_id, match_id)
);
CREATE TABLE user_statistics (
 user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 personal_best_wpm NUMERIC(7,2) NOT NULL DEFAULT 0 CHECK (personal_best_wpm >= 0),
 average_accuracy NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (average_accuracy BETWEEN 0 AND 100),
 total_matches INTEGER NOT NULL DEFAULT 0 CHECK (total_matches >= 0),
 total_wins INTEGER NOT NULL DEFAULT 0 CHECK (total_wins >= 0),
 total_solo_sessions INTEGER NOT NULL DEFAULT 0 CHECK (total_solo_sessions >= 0),
 level INTEGER NOT NULL DEFAULT 1 CHECK (level >= 1),
 total_xp BIGINT NOT NULL DEFAULT 0 CHECK (total_xp >= 0),
 current_streak_days INTEGER NOT NULL DEFAULT 0 CHECK (current_streak_days >= 0),
 longest_streak_days INTEGER NOT NULL DEFAULT 0 CHECK (longest_streak_days >= 0),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE achievements (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 code VARCHAR(60) NOT NULL UNIQUE,
 name VARCHAR(100) NOT NULL,
 description TEXT NOT NULL,
 icon_key VARCHAR(80),
 xp_reward INTEGER NOT NULL DEFAULT 0 CHECK (xp_reward >= 0),
 criteria JSONB NOT NULL DEFAULT '{}'::jsonb,
 is_active BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE user_achievements (
 user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 achievement_id UUID NOT NULL REFERENCES achievements(id) ON DELETE RESTRICT,
 progress INTEGER NOT NULL DEFAULT 0 CHECK (progress >= 0),
 unlocked_at TIMESTAMPTZ,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 PRIMARY KEY (user_id, achievement_id)
);
CREATE TABLE daily_challenges (
 id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
 challenge_date DATE NOT NULL,
 code VARCHAR(60) NOT NULL,
 title VARCHAR(120) NOT NULL,
 description TEXT NOT NULL,
 criteria JSONB NOT NULL DEFAULT '{}'::jsonb,
 xp_reward INTEGER NOT NULL DEFAULT 0 CHECK (xp_reward >= 0),
 UNIQUE (challenge_date, code)
);
CREATE TABLE user_challenges (
 user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 challenge_id UUID NOT NULL REFERENCES daily_challenges(id) ON DELETE CASCADE,
 progress INTEGER NOT NULL DEFAULT 0 CHECK (progress >= 0),
 status challenge_status NOT NULL DEFAULT 'in_progress',
 completed_at TIMESTAMPTZ,
 claimed_at TIMESTAMPTZ,
 PRIMARY KEY (user_id, challenge_id)
);
CREATE TABLE leaderboard_snapshots (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 period_type VARCHAR(10) NOT NULL CHECK (period_type IN ('daily', 'weekly', 'season', 'all_time')),
 period_start DATE NOT NULL,
 period_end DATE NOT NULL,
 user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 position INTEGER NOT NULL CHECK (position > 0),
 rating INTEGER,
 wpm NUMERIC(7,2),
 score BIGINT,
 created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
 UNIQUE (period_type, period_start, period_end, user_id),
 CHECK (period_end >= period_start)
);
CREATE INDEX idx_matches_status_created ON matches (status, created_at DESC);
CREATE INDEX idx_matches_created_by ON matches (created_by, created_at DESC);
CREATE INDEX idx_match_participants_user ON match_participants (user_id, joined_at DESC);
CREATE INDEX idx_match_participants_leaderboard ON match_participants (placement, wpm DESC);
CREATE INDEX idx_rating_history_user_date ON rating_history (user_id, created_at DESC);
CREATE INDEX idx_typing_texts_language_difficulty ON typing_texts (language, difficulty) WHERE is_active = TRUE;
CREATE INDEX idx_daily_challenges_date ON daily_challenges (challenge_date);
CREATE INDEX idx_leaderboard_snapshots_period_position ON leaderboard_snapshots (period_type, period_start, position);
CREATE FUNCTION create_user_companion_records()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
 INSERT INTO user_settings (user_id) VALUES (NEW.id);
 INSERT INTO user_statistics (user_id) VALUES (NEW.id);
 INSERT INTO player_ratings (user_id) VALUES (NEW.id);
 RETURN NEW;
END;
$$;
CREATE TRIGGER trg_users_create_companion_records
AFTER INSERT ON users
FOR EACH ROW EXECUTE FUNCTION create_user_companion_records();
COMMIT;
