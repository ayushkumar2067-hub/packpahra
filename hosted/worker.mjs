export default {
  async fetch(request) {
    const path=new URL(request.url).pathname;
    if(!['GET','HEAD'].includes(request.method)||!Object.hasOwn(assets,path)) return new Response('Not found',{status:404});
    const [type,body]=assets[path];
    return new Response(request.method==='HEAD'?null:body,{headers:{'content-type':type+'; charset=utf-8',
      'x-content-type-options':'nosniff','referrer-policy':'no-referrer','cache-control':'no-cache',
      'content-security-policy':"default-src 'self'; media-src https://raw.githubusercontent.com; connect-src 'self' https://registry.npmjs.org https://pypi.org https://api.osv.dev; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'"}})
  }
}
