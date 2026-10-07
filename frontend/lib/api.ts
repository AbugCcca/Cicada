const base = process.env.NEXT_PUBLIC_API_BASE_URL || '/api';
export function token() { return typeof window === 'undefined' ? '' : localStorage.getItem('cicada-token') || ''; }
export class ApiError extends Error { constructor(message:string, public status:number) { super(message); } }
export async function request<T>(path:string, options:RequestInit={}):Promise<T> {
  const headers = new Headers(options.headers);
  if (token()) headers.set('Authorization',`Bearer ${token()}`);
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type','application/json');
  let response:Response;
  try { response=await fetch(`${base}${path}`,{...options,headers}); } catch { throw new ApiError('无法连接服务。请确认 Python API 已启动，再重试。',0); }
  if (!response.ok) { const body=await response.json().catch(()=>({detail:`请求失败 (${response.status})`})); throw new ApiError(typeof body.detail==='string'?body.detail:JSON.stringify(body.detail),response.status); }
  if (response.status===204) return undefined as T;
  return await response.json() as T;
}
export const get=<T>(path:string)=>request<T>(path);
export const post=<T>(path:string,body?:unknown)=>request<T>(path,{method:'POST',body:body===undefined?undefined:JSON.stringify(body)});
export const patch=<T>(path:string,body:unknown)=>request<T>(path,{method:'PATCH',body:JSON.stringify(body)});
export const del=(path:string)=>request<void>(path,{method:'DELETE'});
export async function blob(path:string,body?:unknown) {
  const headers:Record<string,string>={Authorization:`Bearer ${token()}`};
  if (body) headers['Content-Type']='application/json';
  const response=await fetch(`${base}${path}`,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined});
  if (!response.ok) { const error=await response.json().catch(()=>({detail:'文件读取失败，请重试。'})); throw new ApiError(error.detail,response.status); }
  return response.blob();
}
export async function download(path:string,filename:string) { const url=URL.createObjectURL(await blob(path));const a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000); }
