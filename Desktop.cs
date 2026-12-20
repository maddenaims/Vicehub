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
            if(kind=="hub-close"){BeginInvoke(new Action(Close));return;}  // an update is waiting for the app to close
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
    protected override void OnHandleCreated(EventArgs e){base.OnHandleCreated(e);ApplyFrame();}
    public HubWindow() {
        Text="Vicehub";BackColor=Color.FromArgb(16,19,24);StartPosition=FormStartPosition.CenterScreen;
        ClientSize=new Size(1440,900);MinimumSize=new Size(880,640);
        if(File.Exists(Path.Combine(home,"Vicehub.ico")))Icon=new Icon(Path.Combine(home,"Vicehub.ico"));
        loading.Text="Starting Vicehub…";loading.ForeColor=Color.FromArgb(189,237,148);loading.Font=new Font("Segoe UI",18,FontStyle.Bold);loading.TextAlign=ContentAlignment.MiddleCenter;loading.Dock=DockStyle.Fill;
        view.Dock=DockStyle.Fill;view.DefaultBackgroundColor=BackColor;view.Visible=false;
        view.CreationProperties=new CoreWebView2CreationProperties { UserDataFolder=Path.Combine(home,"data","desktop-webview") };
        Controls.Add(view);Controls.Add(loading);
        Shown+=async delegate { await InitializeHub(); };
        FormClosed+=delegate { if(overlay!=null)overlay.Stop(); StopWorker(); };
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
