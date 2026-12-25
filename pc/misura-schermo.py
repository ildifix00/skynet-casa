# Sul Raspberry: apre per poco una seconda finestra di Skynet e misura i fotogrammi veri. Uso: misura-schermo.py [indirizzo] [foto.png]
import asyncio,base64,json,os,shutil,subprocess,sys,tempfile
import aiohttp
URL=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8790";FOTO=sys.argv[2] if len(sys.argv)>2 else ""
JS="""new Promise(fine=>{const v=[];let p=performance.now(),da=p;requestAnimationFrame(function f(o){v.push(o-p);p=o;if(o-da<%d)requestAnimationFrame(f);else{v.shift();v.sort((a,b)=>a-b);const s=v.reduce((a,b)=>a+b,0);fine({fps:+(1000*v.length/s).toFixed(1),mediana:+v[v.length>>1].toFixed(1),p95:+v[Math.floor(v.length*.95)].toFixed(1),max:+v.at(-1).toFixed(1),oltre25ms:v.filter(x=>x>25).length,n:v.length})}})})"""
async def main():
    prof=tempfile.mkdtemp(prefix="skynet-misura-");env={**os.environ,"XDG_RUNTIME_DIR":f"/run/user/{os.getuid()}","WAYLAND_DISPLAY":"wayland-0"}
    b=subprocess.Popen(["chromium","--ozone-platform=wayland","--kiosk","--noerrdialogs","--password-store=basic","--no-first-run","--remote-debugging-port=9333","--user-data-dir="+prof,URL],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        async with aiohttp.ClientSession() as s:
            pag=None
            for _ in range(40):
                await asyncio.sleep(.5)
                try:
                    async with s.get("http://127.0.0.1:9333/json") as r: pag=next((x for x in await r.json() if x["type"]=="page" and x["url"].startswith("http")),None)
                except aiohttp.ClientError: pass
                if pag: break
            async with s.ws_connect(pag["webSocketDebuggerUrl"],max_msg_size=0) as w:
                n=0
                async def cdp(m,**p):
                    nonlocal n;n+=1;io=n;await w.send_json({"id":io,"method":m,"params":p})
                    while True:
                        r=json.loads((await w.receive()).data)
                        if r.get("id")==io:return r.get("result",r)
                async def js(e):
                    r=await cdp("Runtime.evaluate",expression=e,awaitPromise=True,returnByValue=True);return r.get("result",{}).get("value",r.get("exceptionDetails"))
                await asyncio.sleep(1);await js("fetch('/sveglia',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(()=>1)")
                for _ in range(20):
                    if await js("typeof INVITO=='string'||typeof globo=='object'"):break
                    await asyncio.sleep(.5)
                await js("chiudiFoto()");await asyncio.sleep(1.5)
                if await js("inPausa()"):print("ANIMAZIONE IN PAUSA: misura non valida")
                print("pagina",await js("JSON.stringify({w:innerWidth,h:innerHeight,dpr:devicePixelRatio,pausa:inPausa(),globo:document.getElementById('globo').clientWidth,motore:document.getElementById('globo').dataset.motore||'2d'})"))
                async def prova(nome,ms,prima=""):
                    # fotogrammi della pagina e fotogrammi davvero persi secondo Chromium
                    ev=[];await cdp("Tracing.start",categories="-*,disabled-by-default-devtools.timeline.frame,devtools.timeline.frame",transferMode="ReportEvents")
                    if prima:await js(prima)
                    r=await js(JS%ms);await cdp("Tracing.end")
                    while True:
                        m=json.loads((await w.receive()).data)
                        if m.get("method")=="Tracing.dataCollected":ev+=m["params"]["value"]
                        if m.get("method")=="Tracing.tracingComplete":break
                    c={}
                    for e in ev:
                        if e["name"] in("DroppedFrame","DrawFrame","BeginFrame"):c[e["name"]]=c.get(e["name"],0)+1
                    print(nome,r,c,flush=True)
                await prova("nascita",2400,"globo.nasci(2400)");await asyncio.sleep(1)
                for st in ("riposo","elabora","parla"):await prova(st,4000,f"locale='{st}';mostra()")
                # sotto carico: sintesi vocale e riconoscimento sul Raspberry nello stesso momento
                await prova("con voce al lavoro",6000,"""locale='elabora';mostra();(async()=>{for(let i=0;i<2;i++){const a=await(await post('/tts',{text:'Prova di carico numero '+Date.now()+': ho acceso le luci del corridoio e controllato le notifiche.'})).arrayBuffer()}})();1""")
                await js("locale='';mostra()")
                if FOTO:open(FOTO,"wb").write(base64.b64decode((await cdp("Page.captureScreenshot",format="png"))["data"]))
                await js("document.getElementById('globo').style.display='none'");print("senza globo",await js(JS%3000))
                try: await asyncio.wait_for(cdp("Browser.close"),3)
                except Exception: pass
    finally:
        try:b.wait(5)
        except subprocess.TimeoutExpired:b.terminate();b.wait(5)
        shutil.rmtree(prof,ignore_errors=True)
asyncio.run(main())
