import { createClient } from "@supabase/supabase-js";

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string;
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY as string;

export const supabase =
  supabaseUrl && supabaseAnonKey
    ? createClient(supabaseUrl, supabaseAnonKey, {
        auth: {
          // Persist session in localStorage so page refreshes don't log the user out
          persistSession: true,
          autoRefreshToken: true,
          detectSessionInUrl: true, // Required for OAuth redirect flow
        },
      })
    : null;
