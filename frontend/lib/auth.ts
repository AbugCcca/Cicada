import { createClient, type SupabaseClient } from '@supabase/supabase-js';
let client:SupabaseClient|null=null;
export function supabaseClient(){const url=process.env.NEXT_PUBLIC_SUPABASE_URL,key=process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;if(!url||!key)return null;return client||(client=createClient(url,key));}
export async function signOut(){const supabase=supabaseClient();if(supabase)await supabase.auth.signOut();for(const key of ['cicada-token','cicada-course','cicada-meeting','cicada-report','cicada-phrase'])localStorage.removeItem(key);location.href=location.pathname;}
