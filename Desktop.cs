using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Collections;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Media;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

internal static class Program {
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h,int n);
    [STAThread] static void Main() {
        bool first;
        using (Mutex gate=new Mutex(true,"Local\\Vicehub.Desktop",out first)) {
            if(!first) {
                foreach(Process p in Process.GetProcessesByName("Vicehub")) {
                    if(p.Id!=Process.GetCurrentProcess().Id && p.MainWindowHandle!=IntPtr.Zero) { ShowWindow(p.MainWindowHandle,9);SetForegroundWindow(p.MainWindowHandle);break; }
                }
                return;
            }
            SetProcessDPIAware();Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new HubWindow());
        }
    }
}

internal class HubWindow:Form {
    readonly string home=AppDomain.CurrentDomain.BaseDirectory;
    readonly WebView2 view=new WebView2();
    readonly Label loading=new Label();
    Process worker;
    CaptureOverlay overlay;
    LaunchSplashForm launchSplash;
    NotifyIcon tray;
    string hubUrl="";
    bool closing=false;
    // Hub settings: title bar and border follow the hub theme (Windows 11; Windows 10 gets dark mode only).
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr hwnd,int attr,ref int value,int size);
    int[] frame=null;
    static int ParseColor(object raw){string s=raw as string;if(s==null||!Regex.IsMatch(s,"^#[0-9a-fA-F]{6}$"))return -1;int rgb=Convert.ToInt32(s.Substring(1),16);return ((rgb&0xFF)<<16)|(rgb&0xFF00)|((rgb>>16)&0xFF);}
    void ApplyFrame(){
        if(frame==null||!IsHandleCreated)return;
        int dark=frame[3];DwmSetWindowAttribute(Handle,20,ref dark,4);
        int c=frame[0];DwmSetWindowAttribute(Handle,35,ref c,4);
        int t=frame[1];DwmSetWindowAttribute(Handle,36,ref t,4);
        int b=frame[2];DwmSetWindowAttribute(Handle,34,ref b,4);
    }
    void LoadFrame(){
        try{string f=Path.Combine(home,"data","window-frame.txt");if(!File.Exists(f))return;string[] v=File.ReadAllText(f).Trim().Split(',');
            int[] parsed=new int[]{ParseColor(v[0]),ParseColor(v[1]),ParseColor(v[2]),1};if(parsed[0]>=0&&parsed[1]>=0&&parsed[2]>=0){frame=parsed;BackColor=Color.FromArgb(parsed[0]&0xFF,(parsed[0]>>8)&0xFF,(parsed[0]>>16)&0xFF);}}catch{}
    }
    void InitTray(){
        try{
            tray=new NotifyIcon();
            tray.Text="Vicehub";
            tray.Icon=this.Icon??SystemIcons.Application;
            ContextMenuStrip menu=new ContextMenuStrip();
            menu.Items.Add("Show Vicehub",null,delegate{ RestoreFromTray(); });
            menu.Items.Add("Minimize to Tray",null,delegate{ MinimizeToTray(); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Exit Vicehub",null,delegate{ Close(); });
            tray.ContextMenuStrip=menu;
            tray.DoubleClick+=delegate{ RestoreFromTray(); };
            tray.Visible=true;
        }catch{}
    }
    void MinimizeToTray(){
        try{
            if(tray!=null)tray.Visible=true;
            ShowInTaskbar=false;
            Hide();
        }catch{}
    }
    void RestoreFromTray(){
        try{
            ShowInTaskbar=true;
            if(!Visible)Show();
            if(WindowState==FormWindowState.Minimized)WindowState=FormWindowState.Normal;
            Activate();
            BringToFront();
        }catch{}
    }
    void PickPathDialog(string reqId,string kind,string title,string initial,string filter){
        string chosen="";
        try{
            if(kind=="file"){
                using(OpenFileDialog dlg=new OpenFileDialog()){
                    dlg.Title=String.IsNullOrEmpty(title)?"Choose file":title;
                    if(!String.IsNullOrEmpty(filter))dlg.Filter=filter;
                    if(!String.IsNullOrEmpty(initial)){
                        if(File.Exists(initial)){dlg.InitialDirectory=Path.GetDirectoryName(initial);dlg.FileName=Path.GetFileName(initial);}
                        else if(Directory.Exists(initial))dlg.InitialDirectory=initial;
                    }
                    if(dlg.ShowDialog(this)==DialogResult.OK)chosen=dlg.FileName;
                }
            }else{
                using(FolderBrowserDialog dlg=new FolderBrowserDialog()){
                    dlg.Description=String.IsNullOrEmpty(title)?"Choose folder":title;
                    dlg.ShowNewFolderButton=true;
                    if(!String.IsNullOrEmpty(initial)&&Directory.Exists(initial))dlg.SelectedPath=initial;
                    if(dlg.ShowDialog(this)==DialogResult.OK)chosen=dlg.SelectedPath;
                }
            }
        }catch{}
        try{
            Dictionary<string,object> reply=new Dictionary<string,object>();
            reply["type"]="hub-pick-result";reply["id"]=reqId;reply["path"]=chosen;
            view.CoreWebView2.PostWebMessageAsJson(new JavaScriptSerializer().Serialize(reply));
        }catch{}
    }
    void OnWebMessage(object sender,CoreWebView2WebMessageReceivedEventArgs args){
        try{
            if(hubUrl==""||!args.Source.StartsWith(hubUrl+"/"))return;
            Dictionary<string,object> m=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(args.WebMessageAsJson);
            object type;if(m==null||!m.TryGetValue("type",out type))return;
            string kind=type as string;
            if(kind=="hub-site-download"){
                string request=m["id"] as string, page=m["url"] as string;
                BeginInvoke(new Action(delegate{
                    string id=Guid.NewGuid().ToString("N");
                    string folder=Path.Combine(home,"data","staging","site-"+id);
                    int code=5;
                    try{
                        Directory.CreateDirectory(folder);
                        using(var dialog=new SiteDownload(page,folder,16L*1024*1024*1024)){
                            dialog.StartPosition=FormStartPosition.CenterParent;
                            dialog.ShowDialog(this);
                            code=dialog.Result;
                        }
                    }catch{}
                    if(code!=0)try{Directory.Delete(folder,true);}catch{}
                    if(!IsDisposed)view.CoreWebView2.PostWebMessageAsJson(new JavaScriptSerializer().Serialize(
                        new {type="hub-site-result",request=request,code=code,stage=id}));
                }));
                return;
            }
            if(kind=="hub-close"){BeginInvoke(new Action(Close));return;}  // an update is waiting for the app to close
            if(kind=="hub-minimize-tray"){BeginInvoke(new Action(MinimizeToTray));return;}
            if(kind=="hub-restore-tray"){BeginInvoke(new Action(RestoreFromTray));return;}
            if(kind=="hub-launch-splash"){
                object ol,oa,ob,oi;
                m.TryGetValue("launcher",out ol);m.TryGetValue("accent",out oa);m.TryGetValue("bg",out ob);m.TryGetValue("image",out oi);
                string sl=ol as string??"Grand Theft Auto VI",sa=oa as string??"#9fdcff",sb=ob as string??"#0b0f1a",si=oi as string??"";
                BeginInvoke(new Action(delegate{ ShowLaunchSplash(sl,sa,sb,si); }));
                return;
            }
            if(kind=="hub-launch-splash-hide"){
                BeginInvoke(new Action(delegate{ if(launchSplash!=null)launchSplash.BeginFadeOut(); }));
                return;
            }
            if(kind=="hub-pick-path"){
                object oid,okind,otitle,oinit,ofilter;
                m.TryGetValue("id",out oid);m.TryGetValue("kind",out okind);m.TryGetValue("title",out otitle);m.TryGetValue("initial",out oinit);m.TryGetValue("filter",out ofilter);
                string rid=oid as string??"",pk=okind as string??"folder",pt=otitle as string??"",pi=oinit as string??"",pf=ofilter as string??"";
                BeginInvoke(new Action(()=>PickPathDialog(rid,pk,pt,pi,pf)));
                return;
            }
            if(kind!="hub-theme")return;
            object c,t,b;m.TryGetValue("caption",out c);m.TryGetValue("text",out t);m.TryGetValue("border",out b);
            int[] next=new int[]{ParseColor(c),ParseColor(t),ParseColor(b),1};
            if(next[0]<0||next[1]<0||next[2]<0)return;
            frame=next;ApplyFrame();
            try{File.WriteAllText(Path.Combine(home,"data","window-frame.txt"),(string)c+","+(string)t+","+(string)b);}catch{}
        }catch{}
    }
    void ShowLaunchSplash(string launcher,string accentHex,string bgHex,string imageDataUrl){
        try{if(launchSplash!=null&&!launchSplash.IsDisposed)launchSplash.Close();}catch{}
        Screen scr=Screen.PrimaryScreen??Screen.FromControl(this);
        launchSplash=new LaunchSplashForm(home,scr.Bounds,launcher,accentHex,bgHex,imageDataUrl,delegate{
            try{
                if(view!=null&&view.CoreWebView2!=null){
                    Dictionary<string,object> msg=new Dictionary<string,object>();
                    msg["type"]="hub-launch-splash-dismissed";
                    view.CoreWebView2.PostWebMessageAsJson(new JavaScriptSerializer().Serialize(msg));
                }
            }catch{}
        });
        launchSplash.FormClosed+=delegate{ if(launchSplash!=null&&launchSplash.IsDisposed)launchSplash=null; };
        launchSplash.Show();
    }
    string lastScreenDevice="";
    const int PreferredOuterW=1760;
    const int PreferredOuterH=1082;
    void UpdateMinimumSizeForScreen(Screen scr,bool fitInitial){
        if(scr==null)return;
        Rectangle work=scr.WorkingArea;
        int minW=Math.Min(PreferredOuterW,Math.Max(640,(int)(work.Width*0.95)));
        int minH=Math.Min(PreferredOuterH,Math.Max(480,(int)(work.Height*0.95)));
        MinimumSize=new Size(minW,minH);
        lastScreenDevice=scr.DeviceName;
        if(fitInitial){
            int w=Math.Min(PreferredOuterW,work.Width);
            int h=Math.Min(PreferredOuterH,work.Height);
            Size=new Size(Math.Max(w,minW),Math.Max(h,minH));
        }else if(WindowState==FormWindowState.Normal){
            int w=Math.Min(Math.Max(Width,minW),work.Width);
            int h=Math.Min(Math.Max(Height,minH),work.Height);
            if(w!=Width||h!=Height)Size=new Size(w,h);
        }
    }
    void OnDisplayChanged(object sender,EventArgs e){
        try{if(!IsDisposed)BeginInvoke(new Action(delegate{UpdateMinimumSizeForScreen(Screen.FromControl(this)??Screen.PrimaryScreen,false);}));}catch{}
    }
    protected override void OnHandleCreated(EventArgs e){base.OnHandleCreated(e);ApplyFrame();}
    public HubWindow() {
        Text="Vicehub";BackColor=Color.FromArgb(16,19,24);StartPosition=FormStartPosition.CenterScreen;
        UpdateMinimumSizeForScreen(Screen.PrimaryScreen??Screen.FromControl(this),true);
        LocationChanged+=delegate{
            if(WindowState!=FormWindowState.Normal)return;
            Screen cur=Screen.FromControl(this);
            if(cur!=null&&cur.DeviceName!=lastScreenDevice)UpdateMinimumSizeForScreen(cur,false);
        };
        Microsoft.Win32.SystemEvents.DisplaySettingsChanged+=OnDisplayChanged;
        if(File.Exists(Path.Combine(home,"Vicehub.ico")))Icon=new Icon(Path.Combine(home,"Vicehub.ico"));
        InitTray();
        loading.Text="Starting Vicehub…";loading.ForeColor=Color.FromArgb(189,237,148);loading.Font=new Font("Segoe UI",18,FontStyle.Bold);loading.TextAlign=ContentAlignment.MiddleCenter;loading.Dock=DockStyle.Fill;
        view.Dock=DockStyle.Fill;view.DefaultBackgroundColor=BackColor;view.Visible=false;
        view.CreationProperties=new CoreWebView2CreationProperties { UserDataFolder=Path.Combine(home,"data","desktop-webview") };
        Controls.Add(view);Controls.Add(loading);
        Shown+=async delegate { await InitializeHub(); };
        FormClosed+=delegate { Microsoft.Win32.SystemEvents.DisplaySettingsChanged-=OnDisplayChanged; if(tray!=null){try{tray.Visible=false;tray.Dispose();}catch{} tray=null;} if(launchSplash!=null)try{launchSplash.Close();}catch{} if(overlay!=null)overlay.Stop(); StopWorker(); };
        LoadFrame();view.DefaultBackgroundColor=BackColor;
    }
    async Task InitializeHub() {
        try {
            hubUrl=await Task.Run(new Func<string>(StartWorker));
            await view.EnsureCoreWebView2Async(null);
            view.CoreWebView2.WebMessageReceived+=OnWebMessage;
            view.CoreWebView2.NewWindowRequested+=delegate(object sender,CoreWebView2NewWindowRequestedEventArgs args) { args.Handled=true;OpenExternal(args.Uri); };
            view.CoreWebView2.NavigationStarting+=delegate(object sender,CoreWebView2NavigationStartingEventArgs args) {
                if(args.Uri=="about:blank")return;
                Uri destination;
                if(!Uri.TryCreate(args.Uri,UriKind.Absolute,out destination) || destination.GetLeftPart(UriPartial.Authority)!=hubUrl) {args.Cancel=true;OpenExternal(args.Uri);}
            };
            view.CoreWebView2.NavigationCompleted+=delegate(object sender,CoreWebView2NavigationCompletedEventArgs args) {
                if(args.IsSuccess){loading.Visible=false;view.Visible=true;view.BringToFront();}
                else loading.Text="Vicehub could not load. Close this window and reopen Vicehub.";
            };
            view.CoreWebView2.Navigate(hubUrl);
            overlay=new CaptureOverlay(hubUrl);overlay.Start();
        } catch(Exception ex) {
            loading.Text="Vicehub could not start.\n\n"+ex.Message;
            File.AppendAllText(Path.Combine(home,"desktop-error.log"),DateTime.Now+" "+ex+Environment.NewLine);
        }
    }
    // Prefer bundled standalone Python first, then installer-recorded Python, then standard installs, then PATH.
    string FindPython() {
        string bundled=Path.Combine(home,"python","python.exe");
        if(File.Exists(bundled))return bundled;
        try{string saved=File.ReadAllText(Path.Combine(home,"python-path.txt")).Trim();if(File.Exists(saved))return saved;}catch{}
        string best=null;int bestMinor=11;
        string[] roots={Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","Python"),Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles)};
        foreach(string root in roots){
            if(!Directory.Exists(root))continue;
            foreach(string dir in Directory.GetDirectories(root,"Python3*")){
                Match m=Regex.Match(Path.GetFileName(dir),"^Python3(\\d+)$");int minor;
                if(m.Success&&int.TryParse(m.Groups[1].Value,out minor)&&minor>bestMinor&&File.Exists(Path.Combine(dir,"python.exe"))){best=Path.Combine(dir,"python.exe");bestMinor=minor;}
            }
        }
        return best??"python.exe";
    }
    string StartWorker() {
        string python=FindPython();
        ProcessStartInfo info=new ProcessStartInfo(python,"-u \""+Path.Combine(home,"server.py")+"\" --no-browser");
        info.WorkingDirectory=home;info.UseShellExecute=false;info.CreateNoWindow=true;info.RedirectStandardOutput=true;info.RedirectStandardError=true;info.StandardOutputEncoding=Encoding.UTF8;
        worker=new Process();worker.StartInfo=info;
        worker.ErrorDataReceived+=delegate(object sender,DataReceivedEventArgs e){if(!String.IsNullOrEmpty(e.Data))try{File.AppendAllText(Path.Combine(home,"desktop-server-error.log"),e.Data+Environment.NewLine);}catch{}};
        try{worker.Start();}catch(System.ComponentModel.Win32Exception){worker.Dispose();worker=null;throw new Exception("Python 3.12 or newer was not found. Install it from python.org, then run Install.cmd again.");}
        worker.BeginErrorReadLine();
        Task<string> line=worker.StandardOutput.ReadLineAsync();
        if(!line.Wait(15000))throw new Exception("The local service did not start within 15 seconds.");
        Match found=Regex.Match(line.Result ?? "","http://127\\.0\\.0\\.1:\\d+");
        if(!found.Success)throw new Exception("The local service could not start. Check desktop-server-error.log.");
        return found.Value;
    }
    void OpenExternal(string raw) {
        Uri uri;
        if(Uri.TryCreate(raw,UriKind.Absolute,out uri) && (uri.Scheme=="https"||uri.Scheme=="http"))
            try{Process.Start(new ProcessStartInfo(uri.AbsoluteUri){UseShellExecute=true});}catch{}
    }
    void StopWorker() {
        if(closing)return;closing=true;
        if(worker==null)return;
        try {
            if(!worker.HasExited && hubUrl!="") {
                HttpWebRequest read=(HttpWebRequest)WebRequest.Create(hubUrl+"/api/state");read.Proxy=null;read.Timeout=1500;
                string token;
                using(WebResponse response=read.GetResponse())using(StreamReader reader=new StreamReader(response.GetResponseStream())) {
                    Dictionary<string,object> state=new JavaScriptSerializer().Deserialize<Dictionary<string,object>>(reader.ReadToEnd());token=(string)state["token"];
                }
                HttpWebRequest stop=(HttpWebRequest)WebRequest.Create(hubUrl+"/api/shutdown");stop.Proxy=null;stop.Method="POST";stop.ContentType="application/json";stop.Headers["X-Hub-Token"]=token;stop.Timeout=2000;
                byte[] payload=Encoding.UTF8.GetBytes("{}");stop.ContentLength=payload.Length;using(Stream output=stop.GetRequestStream())output.Write(payload,0,payload.Length);
                using(WebResponse response=stop.GetResponse()){}
                if(!worker.WaitForExit(2000))worker.Kill();
            }
        } catch {try{if(!worker.HasExited)worker.Kill();}catch{}} finally {worker.Dispose();}
    }
}

// In-game F8 confirmation: polls the hub's live capture status (built from the OBS and
// CapFrameX logs) and shows a click-through, never-focused overlay plus a short sound.
internal class CaptureOverlay {
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    readonly string url;
    readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();
    readonly JavaScriptSerializer json=new JavaScriptSerializer();
    readonly ToastForm toast=new ToastForm();
    readonly BadgeForm badge=new BadgeForm();
    SoundPlayer player;
    Dictionary<string,object> status;
    DateTime fetchedAt=DateTime.MinValue,lastFetch=DateTime.MinValue,f8At=DateTime.MinValue,hideAt=DateTime.MaxValue;
    int lastSeq=-1,seqAtF8=-1;
    bool fetching=false,f8Down=false,awaitingF8=false,primed=false;
    public CaptureOverlay(string hubUrl){url=hubUrl+"/api/capture-status";}
    public void Start(){timer.Interval=40;timer.Tick+=Tick;timer.Start();}
    public void Stop(){timer.Stop();try{toast.Close();badge.Close();}catch{}}

    static Dictionary<string,object> D(Dictionary<string,object> d,string k){object v;return d!=null&&d.TryGetValue(k,out v)?v as Dictionary<string,object>:null;}
    static bool B(Dictionary<string,object> d,string k){object v;return d!=null&&d.TryGetValue(k,out v)&&v is bool&&(bool)v;}
    static double N(Dictionary<string,object> d,string k){object v;if(d==null||!d.TryGetValue(k,out v)||v==null)return 0;try{return Convert.ToDouble(v);}catch{return 0;}}
    static string S(Dictionary<string,object> d,string k){object v;return d!=null&&d.TryGetValue(k,out v)&&v!=null?v.ToString():"";}

    void Tick(object sender,EventArgs e){
        bool down=(GetAsyncKeyState(0x77)&0x8000)!=0;
        if(down&&!f8Down){f8At=DateTime.Now;seqAtF8=lastSeq;awaitingF8=true;}
        f8Down=down;
        bool active=status!=null&&(B(D(status,"obs"),"recording")||B(D(status,"cfx"),"capturing"));
        double gap=awaitingF8?250:(active?500:1000);
        if(!fetching&&(DateTime.Now-lastFetch).TotalMilliseconds>=gap)Fetch();
        if(awaitingF8&&(DateTime.Now-f8At).TotalSeconds>3.2){awaitingF8=false;if(lastSeq==seqAtF8&&status!=null)NothingStarted();}
        if(toast.Visible&&DateTime.Now>=hideAt){toast.Hide();hideAt=DateTime.MaxValue;}
        UpdateBadge();
    }
    async void Fetch(){
        fetching=true;lastFetch=DateTime.Now;
        try{
            string text=await Task.Run(new Func<string>(Get));
            Dictionary<string,object> s=json.Deserialize<Dictionary<string,object>>(text);
            if(s==null||!s.ContainsKey("seq"))return;
            status=s;fetchedAt=DateTime.Now;
            int seq=(int)N(s,"seq");
            if(!primed){primed=true;lastSeq=seq;return;}
            if(seq!=lastSeq){lastSeq=seq;awaitingF8=false;Dictionary<string,object> n=D(s,"notice");if(n!=null)ShowNotice(n);}
        }catch{}finally{fetching=false;}
    }
    string Get(){
        HttpWebRequest r=(HttpWebRequest)WebRequest.Create(url);r.Proxy=null;r.Timeout=1500;r.ReadWriteTimeout=1500;
        using(WebResponse resp=r.GetResponse())using(StreamReader reader=new StreamReader(resp.GetResponseStream(),Encoding.UTF8))return reader.ReadToEnd();
    }
    Dictionary<string,object> Settings(){return D(status,"settings");}
    void ShowNotice(Dictionary<string,object> n){
        List<KeyValuePair<bool,string>> lines=new List<KeyValuePair<bool,string>>();
        object raw;
        if(n.TryGetValue("lines",out raw)&&raw is IEnumerable)foreach(object o in (IEnumerable)raw){Dictionary<string,object> l=o as Dictionary<string,object>;if(l!=null)lines.Add(new KeyValuePair<bool,string>(B(l,"ok"),S(l,"text")));}
        Present(S(n,"tone"),S(n,"title"),S(n,"subtitle"),lines);
    }
    void NothingStarted(){
        Dictionary<string,object> obs=D(status,"obs"),cfx=D(status,"cfx");
        if(!B(status,"gameRunning")&&!B(obs,"running")&&!B(cfx,"running"))return;
        List<KeyValuePair<bool,string>> lines=new List<KeyValuePair<bool,string>>();
        lines.Add(new KeyValuePair<bool,string>(B(obs,"recording"),B(obs,"recording")?"OBS is recording video":(B(obs,"running")?"OBS did not react to F8":"OBS is not open: video is NOT recording")));
        lines.Add(new KeyValuePair<bool,string>(B(cfx,"capturing"),B(cfx,"capturing")?"CapFrameX is capturing FPS":(B(cfx,"running")?"CapFrameX did not react to F8":"CapFrameX is not open: no FPS data")));
        Present("warn","NOT RECORDING","F8 was pressed",lines);
    }
    void Present(string tone,string title,string subtitle,List<KeyValuePair<bool,string>> lines){
        Dictionary<string,object> st=Settings();
        if(st==null||B(st,"sound"))PlayTone(tone);
        if(st!=null&&!B(st,"overlay"))return;
        toast.SetContent(tone,title,subtitle,lines);
        Rectangle area=TargetScreen().Bounds;
        toast.Place(new Point(area.Left+(area.Width-toast.Width)/2,area.Top+(int)(area.Height*0.06)));
        hideAt=DateTime.Now.AddSeconds(tone=="warn"?7:4.5);
    }
    Screen TargetScreen(){IntPtr fg=GetForegroundWindow();return fg!=IntPtr.Zero?Screen.FromHandle(fg):Screen.PrimaryScreen;}
    void UpdateBadge(){
        Dictionary<string,object> st=Settings(),obs=D(status,"obs"),cfx=D(status,"cfx");
        bool rec=B(obs,"recording"),cap=B(cfx,"capturing");
        if(status==null||(st!=null&&!B(st,"indicator"))||(!rec&&!cap)||(DateTime.Now-fetchedAt).TotalSeconds>10){if(badge.Visible)badge.Hide();return;}
        double since=(DateTime.Now-fetchedAt).TotalSeconds,elapsed=(rec?N(obs,"elapsed"):N(cfx,"elapsed"))+since;
        TimeSpan t=TimeSpan.FromSeconds(Math.Max(0,elapsed));
        string clock=t.TotalHours>=1?((int)t.TotalHours)+":"+t.Minutes.ToString("00")+":"+t.Seconds.ToString("00"):t.Minutes+":"+t.Seconds.ToString("00");
        string text=rec&&cap?"REC "+clock+" \u00b7 FPS":(rec?"REC "+clock+" \u00b7 NO FPS":"FPS ONLY \u00b7 NO VIDEO");
        badge.SetText(text,rec&&cap);
        Rectangle area=TargetScreen().Bounds;
        badge.Place(new Point(area.Right-badge.Width-(int)(18*badge.Dpi),area.Top+(int)(18*badge.Dpi)));
    }
    void PlayTone(string tone){
        int[][] notes=tone=="rec"?new int[][]{new int[]{660,90},new int[]{0,40},new int[]{990,140}}:
                      tone=="stop"?new int[][]{new int[]{880,90},new int[]{0,40},new int[]{520,160}}:
                      new int[][]{new int[]{300,130},new int[]{0,70},new int[]{300,130},new int[]{0,70},new int[]{300,130}};
        try{player=new SoundPlayer(new MemoryStream(Wave(notes)));player.Play();}catch{}
    }
    static byte[] Wave(int[][] notes){
        const int rate=44100;int samples=0;foreach(int[] n in notes)samples+=rate*n[1]/1000;
        MemoryStream ms=new MemoryStream();BinaryWriter w=new BinaryWriter(ms);
        w.Write(Encoding.ASCII.GetBytes("RIFF"));w.Write(36+samples*2);w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));w.Write(16);w.Write((short)1);w.Write((short)1);w.Write(rate);w.Write(rate*2);w.Write((short)2);w.Write((short)16);
        w.Write(Encoding.ASCII.GetBytes("data"));w.Write(samples*2);
        foreach(int[] n in notes){int count=rate*n[1]/1000;for(int i=0;i<count;i++){double env=Math.Min(1.0,Math.Min(i,count-i)/(rate*0.008));double v=n[0]==0?0:Math.Sin(2*Math.PI*n[0]*i/rate)*0.28*env;w.Write((short)(v*short.MaxValue));}}
        w.Flush();return ms.ToArray();
    }
}

internal class OverlayForm:Form {
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int cx,int cy,uint flags);
    public float Dpi=1f;
    DateTime placedAt=DateTime.MinValue;Rectangle placed=Rectangle.Empty;
    public OverlayForm(){FormBorderStyle=FormBorderStyle.None;ShowInTaskbar=false;TopMost=true;StartPosition=FormStartPosition.Manual;DoubleBuffered=true;BackColor=Color.FromArgb(18,22,28);Opacity=0.94;
        using(Graphics g=CreateGraphics())Dpi=g.DpiX/96f;}
    protected override bool ShowWithoutActivation{get{return true;}}
    protected override CreateParams CreateParams{get{CreateParams cp=base.CreateParams;cp.ExStyle|=0x08|0x20|0x80|0x80000|0x08000000;return cp;}}
    public void Place(Point p){
        Rectangle want=new Rectangle(p,Size);
        if(Visible&&want==placed&&(DateTime.Now-placedAt).TotalSeconds<1)return;
        if(want.Size!=placed.Size){Region old=Region;Region=Rounded(new Rectangle(0,0,Width,Height),(int)(14*Dpi));if(old!=null)old.Dispose();}
        Location=p;
        if(!Visible)Show();
        SetWindowPos(Handle,new IntPtr(-1),p.X,p.Y,Width,Height,0x0010|0x0040);
        placed=want;placedAt=DateTime.Now;
    }
    public static Region Rounded(Rectangle r,int radius){using(GraphicsPath path=RoundPath(r,radius))return new Region(path);}
    public static GraphicsPath RoundPath(Rectangle r,int radius){GraphicsPath p=new GraphicsPath();int d=radius*2;p.AddArc(r.X,r.Y,d,d,180,90);p.AddArc(r.Right-d,r.Y,d,d,270,90);p.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);p.AddArc(r.X,r.Bottom-d,d,d,90,90);p.CloseFigure();return p;}
    public static Color ToneColor(string tone){return tone=="rec"?Color.FromArgb(229,72,77):tone=="stop"?Color.FromArgb(189,237,148):Color.FromArgb(245,165,36);}
}

internal class ToastForm:OverlayForm {
    string tone="rec",title="",subtitle="";List<KeyValuePair<bool,string>> lines=new List<KeyValuePair<bool,string>>();
    readonly Font titleFont,subFont,lineFont;
    public ToastForm(){titleFont=new Font("Segoe UI",17,FontStyle.Bold);subFont=new Font("Segoe UI",10);lineFont=new Font("Segoe UI",11);}
    public void SetContent(string t,string ti,string sub,List<KeyValuePair<bool,string>> l){
        tone=t;title=ti;subtitle=sub;lines=l;
        int width=(int)(360*Dpi);
        using(Graphics g=CreateGraphics()){
            width=Math.Max(width,(int)(g.MeasureString(title,titleFont).Width+90*Dpi));
            width=Math.Max(width,(int)(g.MeasureString(subtitle,subFont).Width+90*Dpi));
            foreach(KeyValuePair<bool,string> x in lines)width=Math.Max(width,(int)(g.MeasureString(x.Value,lineFont).Width+90*Dpi));
        }
        Size=new Size(Math.Min(width,(int)(760*Dpi)),(int)((84+lines.Count*30)*Dpi));
        Invalidate();
    }
    protected override void OnPaint(PaintEventArgs e){
        Graphics g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;g.TextRenderingHint=System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
        Color c=ToneColor(tone);float s=Dpi;
        using(SolidBrush bar=new SolidBrush(c))g.FillRectangle(bar,0,0,6*s,Height);
        using(SolidBrush dot=new SolidBrush(c)){
            if(tone=="stop")g.FillRectangle(dot,24*s,22*s,18*s,18*s);
            else if(tone=="warn"){PointF[] tri={new PointF(33*s,19*s),new PointF(44*s,41*s),new PointF(22*s,41*s)};g.FillPolygon(dot,tri);}
            else g.FillEllipse(dot,23*s,21*s,20*s,20*s);
        }
        using(SolidBrush white=new SolidBrush(Color.FromArgb(237,240,237)))g.DrawString(title,titleFont,white,56*s,12*s);
        using(SolidBrush muted=new SolidBrush(Color.FromArgb(156,169,173)))g.DrawString(subtitle,subFont,muted,58*s,46*s);
        float y=76*s;
        foreach(KeyValuePair<bool,string> l in lines){
            Color m=l.Key?Color.FromArgb(189,237,148):Color.FromArgb(255,120,110);
            using(Pen pen=new Pen(m,2.4f*s)){pen.StartCap=pen.EndCap=LineCap.Round;
                if(l.Key){g.DrawLine(pen,26*s,y+11*s,31*s,y+16*s);g.DrawLine(pen,31*s,y+16*s,40*s,y+6*s);}
                else{g.DrawLine(pen,27*s,y+6*s,37*s,y+16*s);g.DrawLine(pen,37*s,y+6*s,27*s,y+16*s);}}
            using(SolidBrush b=new SolidBrush(l.Key?Color.FromArgb(237,240,237):Color.FromArgb(255,190,180)))g.DrawString(l.Value,lineFont,b,56*s,y);
            y+=30*s;
        }
    }
}

internal class BadgeForm:OverlayForm {
    string text="";bool healthy=true;readonly Font font=new Font("Segoe UI",10,FontStyle.Bold);
    public void SetText(string t,bool ok){
        if(t==text&&ok==healthy&&Visible)return;
        text=t;healthy=ok;
        using(Graphics g=CreateGraphics())Size=new Size((int)(g.MeasureString(text,font).Width+38*Dpi),(int)(30*Dpi));
        Invalidate();
    }
    protected override void OnPaint(PaintEventArgs e){
        Graphics g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;float s=Dpi;
        Color c=healthy?Color.FromArgb(229,72,77):Color.FromArgb(245,165,36);
        using(SolidBrush dot=new SolidBrush(c))g.FillEllipse(dot,11*s,10*s,10*s,10*s);
        using(SolidBrush white=new SolidBrush(Color.FromArgb(237,240,237)))g.DrawString(text,font,white,26*s,5*s);
    }
}

// Native borderless topmost launch splash: cycles 10 static GTA VI posters with smooth crossfades,
// monitors shader prewarming, auto-presses Spacebar to pass the continue prompt, then fades into the game.
internal class LaunchSplashForm:Form {
    delegate bool EnumWindowsProc(IntPtr hwnd,IntPtr lParam);
    delegate IntPtr LowLevelKeyboardProc(int nCode,IntPtr wParam,IntPtr lParam);
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int Left,Top,Right,Bottom; }
    [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public InputUnion u; }
    [StructLayout(LayoutKind.Explicit)] struct InputUnion {
        [FieldOffset(0)] public MOUSEINPUT mi;
        [FieldOffset(0)] public KEYBDINPUT ki;
        [FieldOffset(0)] public HARDWAREINPUT hi;
    }
    [StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT { public int dx,dy; public uint mouseData,dwFlags,time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] struct KEYBDINPUT { public ushort wVk,wScan; public uint dwFlags,time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)] struct HARDWAREINPUT { public uint uMsg; public ushort wParamL,wParamH; }

    [DllImport("user32.dll")] static extern bool EnumWindows(EnumWindowsProc lpEnumFunc,IntPtr lParam);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hWnd,out uint lpdwProcessId);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr hWnd,out RECT lpRect);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr hWnd,IntPtr hdcBlt,uint nFlags);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool AttachThreadInput(uint idAttach,uint idAttachTo,bool fAttach);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int cx,int cy,uint flags);
    [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint nInputs,INPUT[] pInputs,int cbSize);
    [DllImport("user32.dll",SetLastError=true)] static extern IntPtr SetWindowsHookEx(int idHook,LowLevelKeyboardProc lpfn,IntPtr hMod,uint dwThreadId);
    [DllImport("user32.dll",SetLastError=true)] static extern bool UnhookWindowsHookEx(IntPtr hhk);
    [DllImport("user32.dll",SetLastError=true)] static extern IntPtr CallNextHookEx(IntPtr hhk,int nCode,IntPtr wParam,IntPtr lParam);
    [DllImport("kernel32.dll",CharSet=CharSet.Auto,SetLastError=true)] static extern IntPtr GetModuleHandle(string lpModuleName);
    [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
    [DllImport("kernel32.dll",SetLastError=true)] static extern IntPtr OpenProcess(uint access,bool inherit,uint pid);
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool QueryFullProcessImageName(IntPtr hProc,int flags,StringBuilder text,ref int size);
    [DllImport("kernel32.dll",SetLastError=true)] static extern bool CloseHandle(IntPtr h);

    static readonly HashSet<string> GameExes=new HashSet<string>(StringComparer.OrdinalIgnoreCase){
        "vodka.exe","larp.exe","americas.exe","gta6.exe","game_scarlett_master.exe",
        "larpmorebetter.exe","larpcity.exe","victorysuspect.exe","victory-suspect.exe"
    };

    const double PosterHoldSec=4.2;
    const double PosterFadeSec=1.0;

    readonly System.Windows.Forms.Timer animTimer=new System.Windows.Forms.Timer();
    readonly JavaScriptSerializer json=new JavaScriptSerializer();
    readonly Random rng=new Random(Guid.NewGuid().GetHashCode());
    readonly List<string> posterPaths=new List<string>();
    readonly string launcherName;
    readonly Color accentColor,bgColor;
    readonly DateTime startedAt=DateTime.UtcNow;
    readonly float dpi=1f;
    readonly Font eyebrowFont,titleFont,stageFont,hintFont;

    Bitmap currentBmp,nextBmp;
    int posterIndex=0;
    double posterElapsed=0;
    bool crossfading=false;
    float crossfadeAlpha=0f;

    DateTime lastTick=DateTime.UtcNow,lastProbe=DateTime.MinValue,gameSeenAt=DateTime.MinValue;
    DateTime readyAt=DateTime.MinValue,prewarmDoneAt=DateTime.MinValue,lastPrewarmActivity=DateTime.MinValue;
    IntPtr gameHwnd=IntPtr.Zero;
    uint gamePid=0;
    string gameRootDir="",gameExeDir="";
    string stageText;
    double animSec=0;
    int shaderDone=0,shaderTotal=0;
    readonly Action onVisualDismiss;
    LowLevelKeyboardProc escHookProc;
    IntPtr escHook=IntPtr.Zero;
    bool sawPrewarm=false,logShadersReady=false,gameEnteredLoading=false,autoContinueStarted=false;
    bool hidingVisual=false,visualHidden=false,fadingOut=false,closingSelf=false;

    static Color ParseHexColor(string hex,Color fallback){
        if(String.IsNullOrEmpty(hex))return fallback;
        hex=hex.Trim();
        if(!Regex.IsMatch(hex,"^#[0-9a-fA-F]{6}$"))return fallback;
        try{return Color.FromArgb(Convert.ToInt32(hex.Substring(1,2),16),Convert.ToInt32(hex.Substring(3,2),16),Convert.ToInt32(hex.Substring(5,2),16));}
        catch{return fallback;}
    }
    static Bitmap FitToBounds(Image src,int targetW,int targetH){
        Bitmap dst=new Bitmap(Math.Max(1,targetW),Math.Max(1,targetH),System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
        using(Graphics g=Graphics.FromImage(dst)){
            g.InterpolationMode=InterpolationMode.HighQualityBicubic;
            g.SmoothingMode=SmoothingMode.HighQuality;
            g.PixelOffsetMode=PixelOffsetMode.HighQuality;
            float scale=Math.Max((float)targetW/src.Width,(float)targetH/src.Height);
            float dw=src.Width*scale,dh=src.Height*scale;
            g.DrawImage(src,(targetW-dw)/2f,(targetH-dh)/2f,dw,dh);
        }
        return dst;
    }
    static Bitmap LoadPosterFile(string path,int targetW,int targetH){
        try{
            using(FileStream fs=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite))
            using(Image img=Image.FromStream(fs))
                return FitToBounds(img,targetW,targetH);
        }catch{return null;}
    }
    static Bitmap DecodeDataUrl(string dataUrl,int targetW,int targetH){
        if(String.IsNullOrEmpty(dataUrl))return null;
        try{
            int comma=dataUrl.IndexOf(',');
            string b64=comma>=0?dataUrl.Substring(comma+1):dataUrl;
            byte[] bytes=Convert.FromBase64String(b64);
            using(MemoryStream ms=new MemoryStream(bytes))
            using(Image img=Image.FromStream(ms))
                return FitToBounds(img,targetW,targetH);
        }catch{return null;}
    }
    void ShufflePosters(string avoidFirst){
        for(int i=posterPaths.Count-1;i>0;i--){
            int j=rng.Next(i+1);
            string tmp=posterPaths[i];posterPaths[i]=posterPaths[j];posterPaths[j]=tmp;
        }
        if(posterPaths.Count>1&&!String.IsNullOrEmpty(avoidFirst)&&posterPaths[0]==avoidFirst){
            string tmp=posterPaths[0];posterPaths[0]=posterPaths[1];posterPaths[1]=tmp;
        }
    }

    public LaunchSplashForm(string homeDir,Rectangle bounds,string launcher,string accentHex,string bgHex,string imageDataUrl,Action onDismiss){
        onVisualDismiss=onDismiss;
        launcherName=String.IsNullOrWhiteSpace(launcher)?"Grand Theft Auto VI":launcher.Trim();
        accentColor=ParseHexColor(accentHex,Color.FromArgb(159,220,255));
        bgColor=ParseHexColor(bgHex,Color.FromArgb(11,15,26));
        stageText="Starting "+launcherName+"…";

        FormBorderStyle=FormBorderStyle.None;
        ShowInTaskbar=false;
        TopMost=true;
        StartPosition=FormStartPosition.Manual;
        Bounds=bounds;
        DoubleBuffered=true;
        BackColor=bgColor;
        Opacity=0.0;
        KeyPreview=true;

        using(Graphics g=CreateGraphics())dpi=g.DpiX/96f;
        eyebrowFont=new Font("Segoe UI",11,FontStyle.Bold);
        titleFont=new Font("Segoe UI",30,FontStyle.Bold);
        stageFont=new Font("Segoe UI",13,FontStyle.Regular);
        hintFont=new Font("Segoe UI",10,FontStyle.Regular);

        // Load and shuffle the 10 GTA VI splash posters from default-art\splash
        try{
            string splashDir=Path.Combine(homeDir,"default-art","splash");
            if(Directory.Exists(splashDir)){
                foreach(string f in Directory.GetFiles(splashDir)){
                    string ext=Path.GetExtension(f).ToLowerInvariant();
                    if(ext==".jpg"||ext==".jpeg"||ext==".png")posterPaths.Add(f);
                }
            }
        }catch{}

        if(posterPaths.Count>0){
            ShufflePosters(null);
            currentBmp=LoadPosterFile(posterPaths[0],bounds.Width,bounds.Height);
        }
        if(currentBmp==null){
            currentBmp=DecodeDataUrl(imageDataUrl,bounds.Width,bounds.Height);
        }

        KeyDown+=delegate(object s,KeyEventArgs e){ if(e.KeyCode==Keys.Escape){ e.Handled=true; HideVisualOnly(); } };
        MouseClick+=delegate{ HideVisualOnly(); };
        InstallEscHook();

        lastTick=DateTime.UtcNow;
        animTimer.Interval=16;
        animTimer.Tick+=OnTick;
        animTimer.Start();
    }

    void InstallEscHook(){
        try{
            if(escHook!=IntPtr.Zero)return;
            escHookProc=EscHookCallback;
            escHook=SetWindowsHookEx(13,escHookProc,GetModuleHandle(null),0);
        }catch{}
    }
    void UninstallEscHook(){
        try{
            if(escHook!=IntPtr.Zero){
                UnhookWindowsHookEx(escHook);
                escHook=IntPtr.Zero;
            }
        }catch{}
    }
    IntPtr EscHookCallback(int nCode,IntPtr wParam,IntPtr lParam){
        if(nCode>=0&&!visualHidden&&!fadingOut&&!closingSelf){
            int vk=Marshal.ReadInt32(lParam);
            if(vk==0x1B){
                int msg=wParam.ToInt32();
                if(msg==0x0100||msg==0x0104){
                    if(!hidingVisual){
                        try{ if(!IsDisposed&&IsHandleCreated)BeginInvoke(new Action(HideVisualOnly)); }catch{}
                    }
                    return (IntPtr)1;
                }
                if(msg==0x0101||msg==0x0105){
                    return (IntPtr)1;
                }
            }
        }
        return CallNextHookEx(escHook,nCode,wParam,lParam);
    }

    public void HideVisualOnly(){
        if(hidingVisual||visualHidden||fadingOut||closingSelf)return;
        hidingVisual=true;
        if(onVisualDismiss!=null){try{onVisualDismiss();}catch{}}
        if(gameHwnd!=IntPtr.Zero){try{ForceFocusWindow(gameHwnd);}catch{}}
    }

    public void BeginFadeOut(){
        if(fadingOut||closingSelf)return;
        fadingOut=true;
        UninstallEscHook();
        if(visualHidden){
            closingSelf=true;animTimer.Stop();
            Close();
            return;
        }
        if(gameHwnd!=IntPtr.Zero){try{ForceFocusWindow(gameHwnd);}catch{}}
    }

    void OnTick(object sender,EventArgs e){
        if(closingSelf)return;
        DateTime now=DateTime.UtcNow;
        double dt=Math.Min(0.1,Math.Max(0.0,(now-lastTick).TotalSeconds));
        lastTick=now;
        animSec=(now-startedAt).TotalSeconds;

        if(fadingOut){
            if(visualHidden){
                closingSelf=true;animTimer.Stop();
                Close();
                return;
            }
            double next=Opacity-0.055;
            if(next<=0.01){
                closingSelf=true;animTimer.Stop();
                UninstallEscHook();
                if(gameHwnd!=IntPtr.Zero){try{ForceFocusWindow(gameHwnd);}catch{}}
                Close();
                return;
            }
            Opacity=next;
            Invalidate();
            return;
        }

        if(hidingVisual&&!visualHidden){
            double next=Opacity-0.09;
            if(next<=0.01){
                visualHidden=true;
                hidingVisual=false;
                UninstallEscHook();
                TopMost=false;
                Hide();
                if(currentBmp!=null){currentBmp.Dispose();currentBmp=null;}
                if(nextBmp!=null){nextBmp.Dispose();nextBmp=null;}
                if(gameHwnd!=IntPtr.Zero){try{ForceFocusWindow(gameHwnd);}catch{}}
            }else{
                Opacity=next;
                Invalidate();
            }
        }else if(!visualHidden){
            if(Opacity<1.0)Opacity=Math.Min(1.0,Opacity+0.085);

            // Advance static poster slideshow with smooth fade-in / fade-out crossfade
            if(posterPaths.Count>1){
                posterElapsed+=dt;
                if(!crossfading&&posterElapsed>=PosterHoldSec){
                    string prevPath=posterPaths[posterIndex];
                    posterIndex++;
                    if(posterIndex>=posterPaths.Count){
                        posterIndex=0;
                        ShufflePosters(prevPath);
                    }
                    if(nextBmp!=null){nextBmp.Dispose();nextBmp=null;}
                    nextBmp=LoadPosterFile(posterPaths[posterIndex],Width,Height);
                    if(nextBmp!=null){
                        crossfading=true;
                        crossfadeAlpha=0f;
                    }else{
                        posterElapsed=0;
                    }
                }
                if(crossfading){
                    double t=(posterElapsed-PosterHoldSec)/PosterFadeSec;
                    if(t>=1.0){
                        if(currentBmp!=null)currentBmp.Dispose();
                        currentBmp=nextBmp;
                        nextBmp=null;
                        crossfading=false;
                        crossfadeAlpha=0f;
                        posterElapsed=0;
                    }else{
                        float u=(float)Math.Max(0.0,Math.Min(1.0,t));
                        crossfadeAlpha=u*u*(3f-2f*u); // smoothstep ease
                    }
                }
            }
        }

        if((now-lastProbe).TotalMilliseconds>=250){
            lastProbe=now;
            ProbeGameState();
        }
        if(!visualHidden&&!hidingVisual)Invalidate();
    }

    void ProbeGameState(){
        if(!visualHidden&&!hidingVisual){
            // Keep splash visually above the game window without stealing keyboard focus away from it.
            SetWindowPos(Handle,new IntPtr(-1),0,0,0,0,0x0001|0x0002|0x0010);
        }

        if(gameHwnd==IntPtr.Zero){
            uint pid;string exePath;
            gameHwnd=FindGameWindow(out pid,out exePath);
            if(gameHwnd!=IntPtr.Zero){
                gamePid=pid;
                gameSeenAt=DateTime.UtcNow;
                lastPrewarmActivity=DateTime.UtcNow;
                ResolveLauncherDirs(exePath);
                if(!visualHidden&&!hidingVisual){
                    // Ensure splash covers the exact monitor the game opened on
                    try{
                        Rectangle gb=Screen.FromHandle(gameHwnd).Bounds;
                        if(gb!=Bounds){Bounds=gb;}
                    }catch{}
                }
                stageText="Initializing graphics & shaders…";
            }else if(animSec>=30.0){
                BeginFadeOut();
            }
            return;
        }

        if(!IsWindowVisible(gameHwnd)){
            uint pid;string exePath;
            gameHwnd=FindGameWindow(out pid,out exePath);
            if(gameHwnd!=IntPtr.Zero){gamePid=pid;ResolveLauncherDirs(exePath);}
            else if(animSec>=4.0){BeginFadeOut();return;}
        }

        // 1. Always keep polling launcher shader/loading logs (even while waiting to auto-continue)
        CheckShaderStatus();

        if(gameEnteredLoading){
            stageText="Entering game…";
            BeginFadeOut();
            return;
        }

        if(autoContinueStarted)return;

        if(logShadersReady){
            StartAutoContinueSequence(true,true);
            return;
        }

        if(sawPrewarm){
            if(shaderTotal>0&&shaderDone>=shaderTotal){
                if(prewarmDoneAt==DateTime.MinValue)prewarmDoneAt=DateTime.UtcNow;
                stageText="Shaders compiled — waiting for game…";
                if((DateTime.UtcNow-prewarmDoneAt).TotalSeconds>=1.5){
                    StartAutoContinueSequence(true,true);
                }
                return;
            }
            // Still compiling shaders: keep splash visible (with generous safety timeout)
            if((DateTime.UtcNow-lastPrewarmActivity).TotalSeconds>=45.0||animSec>=240.0){
                BeginFadeOut();
            }
            return;
        }

        // 2. Fallback for launchers without prewarm-progress.json (e.g., VODKA)
        double sinceGame=(DateTime.UtcNow-gameSeenAt).TotalSeconds;
        if(sinceGame<3.5)return; // give LMB time to create prewarm-progress.json before falling back

        int state=InspectWindowFrame(gameHwnd); // 0=blank white, 1=blank black/unreadable, 2=real rendered frame
        if(state==2){
            if(readyAt==DateTime.MinValue){readyAt=DateTime.UtcNow;stageText="Entering game…";}
            else if((DateTime.UtcNow-readyAt).TotalMilliseconds>=450){
                StartAutoContinueSequence(true,false);
            }
        }else if(state==1&&sinceGame>=5.5){
            StartAutoContinueSequence(true,false);
        }else if(sinceGame>=22.0){
            BeginFadeOut();
        }
    }

    void ResolveLauncherDirs(string exePath){
        try{
            if(String.IsNullOrEmpty(exePath))return;
            gameExeDir=Path.GetDirectoryName(exePath)??"";
            string dirName=Path.GetFileName(gameExeDir);
            if(String.Equals(dirName,"bin",StringComparison.OrdinalIgnoreCase)){
                gameRootDir=Path.GetDirectoryName(gameExeDir)??gameExeDir;
            }else{
                gameRootDir=gameExeDir;
            }
        }catch{}
    }

    void CheckShaderStatus(){
        string[] roots=String.Equals(gameRootDir,gameExeDir,StringComparison.OrdinalIgnoreCase)
            ?new string[]{gameRootDir}
            :new string[]{gameRootDir,gameExeDir};

        foreach(string root in roots){
            if(String.IsNullOrEmpty(root))continue;

            // Check logs\prewarm-progress.json
            string prewarmPath=Path.Combine(root,"logs","prewarm-progress.json");
            if(File.Exists(prewarmPath)){
                try{
                    DateTime mtime=File.GetLastWriteTimeUtc(prewarmPath);
                    string raw;
                    using(FileStream fs=new FileStream(prewarmPath,FileMode.Open,FileAccess.Read,FileShare.ReadWrite))
                    using(StreamReader sr=new StreamReader(fs,Encoding.UTF8))
                        raw=sr.ReadToEnd();
                    Dictionary<string,object> d=json.Deserialize<Dictionary<string,object>>(raw);
                    if(d!=null){
                        int pidVal=ReadInt(d,"pid");
                        bool isCurrent=(pidVal>0&&(uint)pidVal==gamePid)||mtime>=startedAt.AddSeconds(-2);
                        if(isCurrent){
                            int done=ReadInt(d,"done"),total=ReadInt(d,"total");
                            if(total>0){
                                sawPrewarm=true;
                                if(done!=shaderDone||total!=shaderTotal)lastPrewarmActivity=DateTime.UtcNow;
                                shaderDone=done;shaderTotal=total;
                                if(done<total){
                                    int pct=(int)Math.Min(99,Math.Round(100.0*done/total));
                                    stageText=String.Format("Compiling shaders ({0:N0} / {1:N0})  •  {2}%",done,total,pct);
                                }else if(prewarmDoneAt==DateTime.MinValue){
                                    prewarmDoneAt=DateTime.UtcNow;
                                }
                            }
                        }
                    }
                }catch{}
            }

            // Check logs\play.log.err for shader completion & post-continue game loading signals
            string errLog=Path.Combine(root,"logs","play.log.err");
            if(File.Exists(errLog)){
                try{
                    DateTime mtime=File.GetLastWriteTimeUtc(errLog);
                    if(mtime>=startedAt.AddSeconds(-2)){
                        string tail=ReadTail(errLog,98304);
                        if(tail.IndexOf("Opus backend selected",StringComparison.OrdinalIgnoreCase)>=0
                            ||tail.IndexOf("Bink movie width=",StringComparison.OrdinalIgnoreCase)>=0
                            ||tail.IndexOf("durable licence asked",StringComparison.OrdinalIgnoreCase)>=0){
                            sawPrewarm=true;
                            if(shaderTotal>0)shaderDone=shaderTotal;
                            logShadersReady=true;
                            gameEnteredLoading=true;
                        }else if(tail.IndexOf("every queued one is made",StringComparison.OrdinalIgnoreCase)>=0){
                            sawPrewarm=true;
                            if(shaderTotal>0)shaderDone=shaderTotal;
                            logShadersReady=true;
                        }else if(!sawPrewarm&&tail.IndexOf("creations in earlier runs are queued",StringComparison.OrdinalIgnoreCase)>=0){
                            sawPrewarm=true;
                            lastPrewarmActivity=DateTime.UtcNow;
                            stageText="Compiling shaders…";
                        }
                    }
                }catch{}
            }
        }
    }

    static int ReadInt(Dictionary<string,object> d,string key){
        object v;if(!d.TryGetValue(key,out v)||v==null)return 0;
        try{return Convert.ToInt32(v);}catch{return 0;}
    }

    static string ReadTail(string path,int maxBytes){
        using(FileStream fs=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite)){
            long len=fs.Length;
            long start=Math.Max(0,len-maxBytes);
            fs.Seek(start,SeekOrigin.Begin);
            byte[] buf=new byte[len-start];
            int read=fs.Read(buf,0,buf.Length);
            return Encoding.UTF8.GetString(buf,0,read);
        }
    }

    void StartAutoContinueSequence(bool sendSpace,bool waitForLogConfirm){
        if(autoContinueStarted)return;
        autoContinueStarted=true;
        stageText="Shaders compiled — preparing continue…";
        IntPtr target=gameHwnd;
        IntPtr splashHandle=Handle;
        Task.Run(delegate{
            try{
                if(sendSpace&&target!=IntPtr.Zero){
                    // Wait 5 seconds after shaders finish so the gray continue prompt is ready to accept input
                    for(int i=0;i<25;i++){
                        if(fadingOut||closingSelf||gameEnteredLoading)break;
                        Thread.Sleep(200);
                    }
                    int maxTries=waitForLogConfirm?6:2;
                    for(int attempt=0;attempt<maxTries;attempt++){
                        if(fadingOut||closingSelf||gameEnteredLoading)break;
                        stageText="Continuing into game…";
                        ForceFocusWindow(target);
                        if(!visualHidden&&!hidingVisual){
                            SetWindowPos(splashHandle,new IntPtr(-1),0,0,0,0,0x0001|0x0002|0x0010);
                        }
                        Thread.Sleep(120);
                        SendShiftKey();
                        for(int w=0;w<8;w++){
                            if(fadingOut||closingSelf||gameEnteredLoading)break;
                            Thread.Sleep(200);
                        }
                    }
                }
            }catch{}
            try{
                if(!IsDisposed&&IsHandleCreated)BeginInvoke(new Action(BeginFadeOut));
            }catch{}
        });
    }

    static void ForceFocusWindow(IntPtr hwnd){
        if(hwnd==IntPtr.Zero)return;
        IntPtr fg=GetForegroundWindow();
        if(fg==hwnd)return;
        uint dummy;
        uint curTid=GetCurrentThreadId();
        uint fgTid=fg!=IntPtr.Zero?GetWindowThreadProcessId(fg,out dummy):0;
        uint tgtTid=GetWindowThreadProcessId(hwnd,out dummy);
        if(fgTid!=0&&fgTid!=curTid)AttachThreadInput(curTid,fgTid,true);
        if(tgtTid!=0&&tgtTid!=curTid)AttachThreadInput(curTid,tgtTid,true);
        try{SetForegroundWindow(hwnd);}
        finally{
            if(tgtTid!=0&&tgtTid!=curTid)AttachThreadInput(curTid,tgtTid,false);
            if(fgTid!=0&&fgTid!=curTid)AttachThreadInput(curTid,fgTid,false);
        }
    }

    static void SendShiftKey(){
        const uint INPUT_KEYBOARD=1;
        const uint KEYEVENTF_KEYUP=0x0002;
        // Send both wVk (VK_LSHIFT = 0xA0) and hardware wScan (0x2A) without KEYEVENTF_SCANCODE so Win32,
        // Raw Input, GameInput, and SDL3 all receive a genuine Left Shift press.
        INPUT[] down=new INPUT[1];
        down[0].type=INPUT_KEYBOARD;
        down[0].u.ki.wVk=0xA0;
        down[0].u.ki.wScan=0x2A;
        down[0].u.ki.dwFlags=0;
        SendInput(1,down,Marshal.SizeOf(typeof(INPUT)));
        Thread.Sleep(100);
        INPUT[] up=new INPUT[1];
        up[0].type=INPUT_KEYBOARD;
        up[0].u.ki.wVk=0xA0;
        up[0].u.ki.wScan=0x2A;
        up[0].u.ki.dwFlags=KEYEVENTF_KEYUP;
        SendInput(1,up,Marshal.SizeOf(typeof(INPUT)));
    }

    IntPtr FindGameWindow(out uint foundPid,out string foundExePath){
        IntPtr found=IntPtr.Zero;
        uint fPid=0;string fPath="";
        IntPtr self=Handle;
        EnumWindows(delegate(IntPtr hwnd,IntPtr lParam){
            if(hwnd==self||!IsWindowVisible(hwnd))return true;
            uint pid;GetWindowThreadProcessId(hwnd,out pid);
            if(pid==0)return true;
            IntPtr hp=OpenProcess(0x1000,false,pid);
            if(hp==IntPtr.Zero)return true;
            string fullPath="",exe="";
            try{
                StringBuilder sb=new StringBuilder(1024);int sz=sb.Capacity;
                if(QueryFullProcessImageName(hp,0,sb,ref sz)){fullPath=sb.ToString();exe=Path.GetFileName(fullPath);}
            }finally{CloseHandle(hp);}
            if(!GameExes.Contains(exe))return true;
            RECT r;if(!GetWindowRect(hwnd,out r))return true;
            if((r.Right-r.Left)<300||(r.Bottom-r.Top)<200)return true;
            found=hwnd;fPid=pid;fPath=fullPath;return false;
        },IntPtr.Zero);
        foundPid=fPid;foundExePath=fPath;
        return found;
    }

    // Returns: 0 = uniform blank white window, 1 = uniform pure black / unreadable, 2 = real rendered content.
    static int InspectWindowFrame(IntPtr hwnd){
        try{
            RECT r;if(!GetWindowRect(hwnd,out r))return 1;
            int w=r.Right-r.Left,h=r.Bottom-r.Top;
            if(w<100||h<100)return 1;
            using(Bitmap full=new Bitmap(w,h,System.Drawing.Imaging.PixelFormat.Format24bppRgb)){
                bool ok=false;
                using(Graphics g=Graphics.FromImage(full)){
                    IntPtr hdc=g.GetHdc();
                    try{ok=PrintWindow(hwnd,hdc,2);}
                    finally{g.ReleaseHdc(hdc);}
                }
                if(!ok)return 1;
                double sum=0;int minL=255,maxL=0,count=0;
                for(int gy=1;gy<=4;gy++){
                    int py=(int)(h*(0.15+gy*0.15));
                    if(py>=h)py=h-1;
                    for(int gx=1;gx<=6;gx++){
                        int px=(int)(w*(0.10+gx*0.13));
                        if(px>=w)px=w-1;
                        Color c=full.GetPixel(px,py);
                        int luma=(int)(0.299*c.R+0.587*c.G+0.114*c.B);
                        sum+=luma;if(luma<minL)minL=luma;if(luma>maxL)maxL=luma;count++;
                    }
                }
                if(count==0)return 1;
                double avg=sum/count;
                int spread=maxL-minL;
                if(avg>235&&spread<18)return 0; // blank white Win32 window
                if(maxL<12&&spread<10)return 1; // pure black DX12/uninitialized
                return 2;
            }
        }catch{return 1;}
    }

    protected override void OnPaint(PaintEventArgs e){
        Graphics g=e.Graphics;
        g.SmoothingMode=SmoothingMode.AntiAlias;
        g.TextRenderingHint=System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
        int W=Width,H=Height;

        // Static poster artwork with smooth fade-in / fade-out crossfade
        if(currentBmp!=null){
            g.DrawImageUnscaled(currentBmp,0,0);
            if(crossfading&&nextBmp!=null&&crossfadeAlpha>0.001f){
                using(System.Drawing.Imaging.ImageAttributes ia=new System.Drawing.Imaging.ImageAttributes()){
                    System.Drawing.Imaging.ColorMatrix cm=new System.Drawing.Imaging.ColorMatrix();
                    cm.Matrix33=crossfadeAlpha;
                    ia.SetColorMatrix(cm,System.Drawing.Imaging.ColorMatrixFlag.Default,System.Drawing.Imaging.ColorAdjustType.Bitmap);
                    g.DrawImage(nextBmp,new Rectangle(0,0,W,H),0,0,nextBmp.Width,nextBmp.Height,GraphicsUnit.Pixel,ia);
                }
            }
        }else{
            using(SolidBrush b=new SolidBrush(bgColor))g.FillRectangle(b,0,0,W,H);
        }

        // Bottom-heavy gradient vignette so poster artwork stays crisp while HUD text stays legible
        using(LinearGradientBrush vig=new LinearGradientBrush(new Rectangle(0,0,W,H),Color.FromArgb(0,bgColor),Color.FromArgb(232,bgColor),LinearGradientMode.Vertical)){
            ColorBlend cb=new ColorBlend();
            cb.Colors=new Color[]{Color.FromArgb(25,bgColor),Color.FromArgb(20,bgColor),Color.FromArgb(145,bgColor),Color.FromArgb(235,bgColor)};
            cb.Positions=new float[]{0f,0.58f,0.82f,1f};
            vig.InterpolationColors=cb;
            g.FillRectangle(vig,0,0,W,H);
        }

        float s=dpi;
        int padX=(int)(72*s),bottomY=H-(int)(92*s);
        int barW=Math.Min((int)(460*s),W-padX*2),barH=Math.Max(4,(int)(5*s));

        // Brand eyebrow
        using(SolidBrush acc=new SolidBrush(accentColor))
            g.DrawString("VICEHUB  •  LAUNCHING",eyebrowFont,acc,padX,bottomY-(int)(104*s));

        // Main title
        using(SolidBrush white=new SolidBrush(Color.FromArgb(245,248,252)))
            g.DrawString(launcherName,titleFont,white,padX-(int)(2*s),bottomY-(int)(80*s));

        // Stage subtitle
        using(SolidBrush muted=new SolidBrush(Color.FromArgb(212,224,236)))
            g.DrawString(stageText,stageFont,muted,padX,bottomY-(int)(28*s));

        // Progress bar (determinate during shader compilation, shimmer otherwise)
        int barY=bottomY+(int)(8*s);
        using(GraphicsPath track=OverlayForm.RoundPath(new Rectangle(padX,barY,barW,barH),barH/2))
        using(SolidBrush tr=new SolidBrush(Color.FromArgb(65,255,255,255)))
            g.FillPath(tr,track);

        if(sawPrewarm&&shaderTotal>0){
            double frac=Math.Max(0.02,Math.Min(1.0,(double)shaderDone/shaderTotal));
            int fillW=Math.Max(barH,(int)(barW*frac));
            using(GraphicsPath fp=OverlayForm.RoundPath(new Rectangle(padX,barY,fillW,barH),barH/2))
            using(LinearGradientBrush fb=new LinearGradientBrush(new Rectangle(padX,barY,Math.Max(2,fillW),barH),accentColor,Color.FromArgb(255,255,255),LinearGradientMode.Horizontal)){
                ColorBlend cb=new ColorBlend();
                cb.Colors=new Color[]{accentColor,accentColor,Color.FromArgb(220,255,255,255)};
                cb.Positions=new float[]{0f,0.82f,1f};
                fb.InterpolationColors=cb;
                g.FillPath(fb,fp);
            }
        }else{
            double cycle=(animSec*0.85)%1.0;
            int segW=(int)(barW*0.34);
            int segX=padX+(int)((barW+segW)*cycle)-segW;
            int clipL=Math.Max(padX,segX),clipR=Math.Min(padX+barW,segX+segW);
            if(clipR>clipL){
                Rectangle segRect=new Rectangle(clipL,barY,clipR-clipL,barH);
                using(LinearGradientBrush sb=new LinearGradientBrush(new Rectangle(segX,barY,Math.Max(2,segW),barH),Color.FromArgb(20,accentColor),Color.FromArgb(255,accentColor),LinearGradientMode.Horizontal)){
                    ColorBlend cb=new ColorBlend();
                    cb.Colors=new Color[]{Color.FromArgb(15,accentColor),accentColor,Color.FromArgb(230,255,255,255),accentColor,Color.FromArgb(15,accentColor)};
                    cb.Positions=new float[]{0f,0.35f,0.5f,0.65f,1f};
                    sb.InterpolationColors=cb;
                    using(GraphicsPath sp=OverlayForm.RoundPath(segRect,barH/2))
                        g.FillPath(sb,sp);
                }
            }
        }

        // Bottom-right Esc hint
        string hint="Press Esc or click anywhere to hide";
        SizeF hs=g.MeasureString(hint,hintFont);
        using(SolidBrush hb=new SolidBrush(Color.FromArgb(155,225,235,245)))
            g.DrawString(hint,hintFont,hb,W-padX-hs.Width,barY-(int)(4*s));
    }

    protected override void Dispose(bool disposing){
        UninstallEscHook();
        if(disposing){
            animTimer.Stop();animTimer.Dispose();
            if(currentBmp!=null)currentBmp.Dispose();
            if(nextBmp!=null)nextBmp.Dispose();
            eyebrowFont.Dispose();titleFont.Dispose();stageFont.Dispose();hintFont.Dispose();
        }
        base.Dispose(disposing);
    }
}
