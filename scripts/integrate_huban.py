from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.js"
CONFIG = ROOT / "index.config.js"

WOGG_MODULE = r'''
// BEGIN MIRAPLAY WOGG REFRESH
const WOGG_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/604.1.14 (KHTML, like Gecko)";
const WOGG_DEFAULT_SITE = "https://www.wogg.net";
const WOGG_CLASSES = [
  {type_id:"1",type_name:"电影"}, {type_id:"2",type_name:"剧集"},
  {type_id:"44",type_name:"臻彩视界"}, {type_id:"3",type_name:"动漫"},
  {type_id:"4",type_name:"综艺"}, {type_id:"6",type_name:"短剧"}, {type_id:"5",type_name:"音乐"}
];
async function woggSiteUrl(server) {
  return (await server.db.getObjectDefault("/wogg", {}))?.url || server.config.wogg?.url || WOGG_DEFAULT_SITE;
}
async function woggHtml(url) {
  const response = await Se.get(url, {timeout:15000,proxy:false,responseType:"text",transformResponse:[data=>data],headers:{"User-Agent":WOGG_UA},validateStatus:status=>status>=200&&status<400});
  return String(response.data || "");
}
function woggAbsolute(url, site) {
  if (!url) return "";
  return /^https?:\/\//i.test(url) ? url : site.replace(/\/+$/, "") + (url.startsWith("/") ? url : "/" + url);
}
function woggCards($, site, searchMode = false) {
  const list = [];
  $(searchMode ? ".module-search-item" : ".module-item").each((_, element) => {
    const item = $(element);
    const link = searchMode ? item.find(".video-serial") : item.find(".module-item-pic a");
    const href = link.attr("href") || item.find('a[href*="/voddetail/"]').first().attr("href");
    const id = (href || "").match(/\/voddetail\/(\d+)\.html/)?.[1];
    if (!id || list.some(video => video.vod_id === id)) return;
    const image = item.find(".module-item-pic img, .lazyload, img").first();
    const picture = image.attr("data-src") || image.attr("data-original") || image.attr("src") || "";
    const title = image.attr("alt") || link.attr("title") || link.text().trim();
    const remarks = (item.find(".module-item-text, .video-serial").first().text() || "").trim();
    list.push({vod_id:id,vod_name:String(title || "").trim(),vod_pic:woggAbsolute(picture,site),vod_remarks:remarks});
  });
  return list;
}
async function woggHome(request) {
  const site = (await woggSiteUrl(request.server)).replace(/\/+$/, "");
  const $ = Bt(await woggHtml(site + "/"));
  const classes = [];
  $('.navbar-item a[href*="vodshow"]').each((_, element) => {
    const link = $(element);
    const id = (link.attr("href") || "").match(/vodshow\/(\d+)/)?.[1];
    const name = (link.attr("title") || link.text() || "").replace(/片库|查看全部影片/g, "").trim();
    if (id && name && !classes.some(item => item.type_id === id)) classes.push({type_id:id,type_name:name});
  });
  return {class:classes.length?classes:WOGG_CLASSES,filters:{},list:woggCards($,site).slice(0,40)};
}
async function woggCategory(request) {
  const body = request.body || request.query || {};
  const site = (await woggSiteUrl(request.server)).replace(/\/+$/, "");
  const id = String(body.id || body.tid || "1");
  const page = Math.max(1,parseInt(body.page || body.pg || 1,10) || 1);
  const $ = Bt(await woggHtml(`${site}/vodshow/${encodeURIComponent(id)}--------${page}---.html`));
  const list = woggCards($,site);
  return {page,pagecount:list.length?page+1:page,limit:list.length||40,total:0,list};
}
async function woggDetail(request) {
  const ids = Array.isArray(request.body?.id) ? request.body.id : [request.body?.id];
  const list = [];
  for (const rawId of ids.filter(Boolean)) {
    const id = String(rawId).match(/\d+/)?.[0] || rawId;
    const site = (await woggSiteUrl(request.server)).replace(/\/+$/, "");
    const $ = Bt(await woggHtml(`${site}/voddetail/${id}.html`));
    const shares = [];
    $(".module-row-title").each((_, element) => {
      const title = ($(element).find("h4").text() || "").replace(/ - 玩偶哥哥/g, "").trim();
      const url = ($(element).find("p").text() || "").trim();
      if (url && $h().some(pan => pan.validator(url))) shares.push({name:title || "网盘",url});
    });
    const video = {
      vod_id:String(id),vod_name:($(".module-info-item h1, h1.title, title").first().text()||"").trim(),
      vod_pic:woggAbsolute($(".module-info-poster img, .module-item-pic img").first().attr("data-src") || $(".module-info-poster img").first().attr("src"),site),
      vod_content:($(".module-info-item-content").first().text()||"").trim(),
      vod_remarks:shares.length?`${shares.length} 个网盘分享`:"未提取到网盘分享"
    };
    if (shares.length) {
      const resolved = await xt(shares.slice(0,6).map(item=>item.url), request);
      video.vod_play_from = resolved.froms || "";
      video.vod_play_url = resolved.urls || "";
    }
    list.push(video);
  }
  return {list};
}
async function woggPlay(request, reply) {
  const id = String(request.body?.id || "");
  if (/^https?:\/\//i.test(id)) return {parse:0,url:id,header:{"User-Agent":WOGG_UA}};
  return wt(request, reply);
}
async function woggSearch(request) {
  const body = request.body || request.query || {};
  const word = String(body.wd || body.key || "").trim();
  const page = Math.max(1,parseInt(body.page || body.pg || 1,10) || 1);
  if (!word) return {page,pagecount:1,list:[]};
  const site = (await woggSiteUrl(request.server)).replace(/\/+$/, "");
  const $ = Bt(await woggHtml(`${site}/vodsearch/${encodeURIComponent(word)}----------${page}---.html`));
  const list = woggCards($,site,true);
  return {page,pagecount:list.length?page+1:page,limit:list.length||40,total:0,list};
}
const woggSite = {
  meta:{key:"wogg",name:"💓玩偶|4K💓",type:3},
  api:async server => {
    server.post("/init", async request => ({url:await woggSiteUrl(request.server)}));
    server.post("/home", woggHome);
    server.post("/homeVideo", woggHome);
    server.post("/category", woggCategory);
    server.post("/detail", woggDetail);
    server.post("/play", woggPlay);
    server.post("/search", woggSearch);
  }
};
// END MIRAPLAY WOGG REFRESH
'''

HUBAN_MODULE = r'''
// BEGIN MIRAPLAY HUBAN INTEGRATION
const HUBAN_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36";
const HUBAN_DEFAULT_SITE = "http://103.217.192.130:16969";
const HUBAN_CLASSES = [
  {type_id:"1",type_name:"电影"}, {type_id:"2",type_name:"剧集"},
  {type_id:"4",type_name:"动漫"}, {type_id:"3",type_name:"综艺"},
  {type_id:"6",type_name:"短剧"}, {type_id:"5",type_name:"精片"}
];
async function hubanSiteUrl(server) {
  return (await server.db.getObjectDefault("/huban", {}))?.url || server.config.huban?.url || HUBAN_DEFAULT_SITE;
}
async function hubanSetSite(server, url) { await server.db.push("/huban/url", url); }
async function hubanSettings(server) {
  server.get("/url", async (req, reply) => reply.send({code:0,data:await hubanSiteUrl(req.server)}));
  server.put("/url", async (req, reply) => { await hubanSetSite(req.server, req.body.url); reply.send({code:0}); });
}
function hubanAbsolute(url, site) {
  if (!url) return "";
  return /^https?:\/\//i.test(url) ? url : site.replace(/\/+$/, "") + (url.startsWith("/") ? url : "/" + url);
}
async function hubanHtml(url) {
  const response = await Se.get(url, {
    timeout: 15000,
    proxy: false,
    responseType: "text",
    transformResponse: [data => data],
    headers: {"User-Agent": HUBAN_UA},
    validateStatus: status => status >= 200 && status < 400
  });
  return String(response.data || "");
}
function hubanCards($, site, searchMode = false) {
  const list = [];
  $(searchMode ? "#main .module-search-item" : "#main .module-item, .module-item").each((_, element) => {
    const item = $(element);
    const link = searchMode ? item.find(".video-info-header h3 a") : item.find(".module-item-pic a");
    const href = link.attr("href") || item.find('a[href*="/vod/detail/"]').first().attr("href");
    const id = (href || "").match(/\/id\/(\d+)/)?.[1];
    if (!id || list.some(video => video.vod_id === id)) return;
    const image = item.find(".module-item-pic img, img.lazy, img").first();
    const picture = image.attr("data-original") || image.attr("data-src") || image.attr("src") || "";
    const title = (searchMode ? link.attr("title") : link.attr("title")) || image.attr("alt") || link.text().trim();
    const remarks = (item.find(".module-item-note, .video-serial, .module-item-text").first().text() || "").trim();
    list.push({vod_id:id,vod_name:String(title || "").trim(),vod_pic:hubanAbsolute(picture,site),vod_remarks:remarks});
  });
  return list;
}
async function hubanHome(request) {
  const site = (await hubanSiteUrl(request.server)).replace(/\/+$/, "");
  const $ = Bt(await hubanHtml(site + "/"));
  const classes = [];
  $('.navbar-item a[href*="/index.php/vod/type/id/"], .navbar-item a[href*="/index.php/vod/show/id/"]').each((_, element) => {
    const link = $(element);
    const id = (link.attr("href") || "").match(/\/id\/(\d+)/)?.[1];
    const name = (link.attr("title") || link.text() || "").trim();
    if (id && name && !classes.some(item => item.type_id === id)) classes.push({type_id:id,type_name:name});
  });
  return {class: classes.length ? classes : HUBAN_CLASSES, filters:{}, list:hubanCards($, site).slice(0,40)};
}
async function hubanCategory(request) {
  const body = request.body || {};
  const site = (await hubanSiteUrl(request.server)).replace(/\/+$/, "");
  const id = String(body.id || body.tid || "1");
  const page = Math.max(1, parseInt(body.page || body.pg || 1, 10) || 1);
  const $ = Bt(await hubanHtml(`${site}/index.php/vod/show/id/${encodeURIComponent(id)}/page/${page}.html`));
  const list = hubanCards($, site);
  return {page,pagecount:list.length ? page + 1 : page,limit:list.length || 40,total:0,list};
}
function hubanShareLinks(html, $) {
  const values = new Set();
  const add = value => {
    if (!value) return;
    let url = String(value).trim().replace(/&amp;/g, "&");
    if (/^https?%3a%2f%2f/i.test(url)) { try { url = decodeURIComponent(url); } catch {} }
    if (/^https?:\/\//i.test(url) && $h().some(pan => pan.validator(url))) values.add(url);
  };
  $('a[href], [data-clipboard-text]').each((_, element) => {
    const node = $(element); add(node.attr("href")); add(node.attr("data-clipboard-text"));
  });
  const source = String(html || "");
  for (const match of source.matchAll(/https?:\/\/[^\s"'<>\\]+/gi)) add(match[0]);
  for (const match of source.matchAll(/https?%3A%2F%2F[^\s"'<>\\]+/gi)) add(match[0]);
  return [...values];
}
async function hubanDetail(request) {
  const ids = Array.isArray(request.body?.id) ? request.body.id : [request.body?.id];
  const list = [];
  for (const rawId of ids.filter(Boolean)) {
    const id = String(rawId).match(/\/id\/(\d+)/)?.[1] || String(rawId).match(/(\d+)$/)?.[1] || rawId;
    const site = (await hubanSiteUrl(request.server)).replace(/\/+$/, "");
    const html = await hubanHtml(`${site}/index.php/vod/detail/id/${encodeURIComponent(id)}.html`);
    const $ = Bt(html);
    const video = {
      vod_id:String(id), vod_name:($(".module-info-item h1, h1.title, title").first().text() || "").trim(),
      vod_pic:hubanAbsolute($(".module-info-poster img, .module-item-pic img").first().attr("data-src") || $(".module-info-poster img").first().attr("src"),site),
      vod_content:($(".module-info-item-content").first().text() || "").trim()
    };
    const shares = hubanShareLinks(html, $);
    video.vod_remarks = shares.length ? `${shares.length} 个网盘分享` : "未提取到网盘分享";
    if (shares.length) {
      const resolved = await xt(shares.slice(0,6), request);
      video.vod_play_from = resolved.froms || "";
      video.vod_play_url = resolved.urls || "";
    }
    list.push(video);
  }
  return {list};
}
async function hubanPlay(request, reply) {
  const id = String(request.body?.id || "");
  if (/^https?:\/\//i.test(id)) return {parse:0,url:id,header:{"User-Agent":HUBAN_UA}};
  return wt(request, reply);
}
async function hubanSearch(request) {
  const body = request.body || {};
  const word = String(body.wd || body.key || "").trim();
  const page = Math.max(1, parseInt(body.page || body.pg || 1, 10) || 1);
  if (!word) return {page,pagecount:1,list:[]};
  const site = (await hubanSiteUrl(request.server)).replace(/\/+$/, "");
  const $ = Bt(await hubanHtml(`${site}/index.php/vod/search/page/${page}/wd/${encodeURIComponent(word)}.html`));
  const list = hubanCards($, site, true);
  return {page,pagecount:list.length ? page + 1 : page,limit:list.length || 40,total:0,list};
}
const hubanSite = {
  meta:{key:"huban",name:"虎斑|4K",type:3},
  api:async server => {
    server.post("/init", async request => ({url:await hubanSiteUrl(request.server)}));
    server.post("/home", hubanHome);
    server.post("/homeVideo", hubanHome);
    server.post("/category", hubanCategory);
    server.post("/detail", hubanDetail);
    server.post("/play", hubanPlay);
    server.post("/search", hubanSearch);
  }
};
// END MIRAPLAY HUBAN INTEGRATION
'''


def patch() -> None:
    text = INDEX.read_text(encoding="utf-8")
    if "BEGIN MIRAPLAY HUBAN INTEGRATION" in text:
        raise SystemExit("huban integration already present")
    marker = "var YFe=["
    if text.count(marker) != 1:
        raise SystemExit(f"unexpected source array marker count: {text.count(marker)}")
    text = text.replace(marker, WOGG_MODULE + HUBAN_MODULE + marker, 1)
    old_array = "var YFe=[CLe,nLe,yLe,jLe,xLe,fLe,eLe,iLe,kLe,VLe,bFe,ILe,SLe,"
    if text.count(old_array) != 1:
        raise SystemExit("unexpected source array start")
    text = text.replace(old_array, "var YFe=[CLe,nLe,yLe,jLe,woggSite,fLe,eLe,iLe,kLe,hubanSite,bFe,SLe,", 1)
    old_settings = 'n.register(ete,{prefix:"/wogg"}),'
    if text.count(old_settings) != 1:
        raise SystemExit("unexpected settings route marker")
    text = text.replace(old_settings, old_settings + 'n.register(hubanSettings,{prefix:"/huban"}),', 1)
    old_tab = r'd.default.createElement(M,{tab:\"\\u73A9\\u5076\\u57DF\\u540D\",key:\"wogg\"},d.default.createElement(lr,{api:\"/wogg/url\",name:\"\\u73A9\\u5076\"})),'
    if text.count(old_tab) != 1:
        raise SystemExit("unexpected settings tab marker")
    new_tab = old_tab + r'd.default.createElement(M,{tab:\"\\u864E\\u6591\\u57DF\\u540D\",key:\"huban\"},d.default.createElement(lr,{api:\"/huban/url\",name:\"\\u864E\\u6591\"})),'
    text = text.replace(old_tab, new_tab, 1)
    INDEX.write_text(text, encoding="utf-8", newline="")

    config = CONFIG.read_text(encoding="utf-8")
    config_marker = '  wogg: {\n    url: "https://www.wogg.net"\n  },'
    if config.count(config_marker) != 1:
        raise SystemExit("unexpected config marker")
    config = config.replace(config_marker, config_marker + '\n  huban: {\n    url: "http://103.217.192.130:16969"\n  },', 1)
    CONFIG.write_text(config, encoding="utf-8", newline="")


if __name__ == "__main__":
    patch()
