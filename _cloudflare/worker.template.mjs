const PRIMARY = 'suncoasttechsupport.com';
const HOST = 'suncoast-business-primary-20261227.iammoeskicova0808.workers.dev';
const FILES = new Set(__PUBLIC_FILES_JSON__);
const ALIASES = new Map([['/it-services','/services/'],['/cybersecurity','/business-security.html'],['/compliance','/wisp-compliance/'],['/contact','/#contact']]);
const PREVIEW_CSP = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data:; connect-src 'self'; form-action 'none'; frame-src 'none'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'";
const headers = (input, preview, error = false) => {
 const h = new Headers(input);
 h.set('X-Content-Type-Options','nosniff');
 if (preview || error) {
  h.set('X-Robots-Tag','noindex, nofollow, noarchive');
  h.set('Cache-Control','no-store');
 }
 if (preview) h.set('Content-Security-Policy',PREVIEW_CSP);
 return h;
};
export default {
 async fetch(request, env) {
  const url = new URL(request.url);
  const preview = url.hostname === HOST;
  const primary = url.hostname === PRIMARY;
  const response = (body,status,extra) => new Response(request.method==='HEAD'?null:body,{status,headers:headers(extra,preview,status>=400)});
  const redirect = (target,status=302) => response(null,status,{'Location':target,'Cache-Control':'no-store'});
  if (!preview && !primary) return response('Not found',404);
  if (primary && url.protocol === 'http:') { url.protocol='https:';return redirect(url.href,308); }
  if (!['GET','HEAD'].includes(request.method)) return response('Method not allowed',405,{'Allow':'GET, HEAD'});
  const path = url.pathname;
  if (preview && path === '/robots.txt') return response(request.method==='HEAD'?null:'User-agent: *\nDisallow: /\n',200,{'Content-Type':'text/plain; charset=utf-8'});
  const alias = ALIASES.get(path.endsWith('/') && path!=='/' ? path.slice(0,-1) : path);
  if(alias) {
   const target=new URL(alias,url.origin);target.search=url.search;return redirect(target.href);
  }
  let file = path;
  if (!FILES.has(file)) {
   if (path.endsWith('/') && FILES.has(path+'index.html')) file = path+'index.html';
   else if (!path.endsWith('/') && FILES.has(path+'/index.html')) {
    const target=new URL(url);target.pathname=path+'/';return redirect(target.href);
   } else return response(request.method==='HEAD'?null:'Not found',404);
  }
  if(preview && file==='/sitemap.xml') return response(request.method==='HEAD'?null:'Preview sitemap unavailable',404);
  const asset=new URL(url);asset.pathname=file;
  try {
   const upstream=await env.ASSETS.fetch(new Request(asset,request));
   // Preserve original bytes and status, but disable indexing and side effects on preview.
   return new Response(upstream.body,{status:upstream.status,statusText:upstream.statusText,headers:headers(upstream.headers,preview,upstream.status>=400)});
  } catch {
   console.error(JSON.stringify({event:'site_asset_failure',path}));
   return response('Service unavailable',503);
  }
 }
};
