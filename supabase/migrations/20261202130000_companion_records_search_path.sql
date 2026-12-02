-- Pin the trigger function's search_path (Supabase advisor 0011) and qualify
-- every table, so a caller cannot redirect the inserts to other objects.
CREATE OR REPLACE FUNCTION public.create_user_companion_records()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.user_settings (user_id) VALUES (NEW.id);
    INSERT INTO public.user_statistics (user_id) VALUES (NEW.id);
    INSERT INTO public.player_ratings (user_id) VALUES (NEW.id);
    RETURN NEW;
END;
$$;
