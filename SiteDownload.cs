using System;
using System.IO;
using System.Web.Script.Serialization;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

class SiteDownload : Form {
    readonly WebView2 browser = new WebView2();
    readonly Timer timer = new Timer { Interval = 300000 };
    CoreWebView2DownloadOperation active;
    int result = 1;
    bool allowed(string url) {
        Uri uri;
        return Uri.TryCreate(url, UriKind.Absolute, out uri) && uri.Scheme == "https"
            && uri.IsDefaultPort && uri.Host == "gta6-mods.fr" && uri.UserInfo == "";
    }
    // Only trust the exact storage URL returned by this mod's preparation response.
    static async Task<string> ReadStorageUrl(CoreWebView2WebResourceResponseView response) {
        try {
            using(var input=await response.GetContentAsync())
            using(var reader=new StreamReader(input)) {
                var json=new JavaScriptSerializer { MaxJsonLength=65536 };
                var reply=json.Deserialize<Dictionary<string,object>>(await reader.ReadToEndAsync());
                var data=reply["data"] as Dictionary<string,object>;
                Uri uri;
                if (true.Equals(reply["success"]) && data!=null && data.ContainsKey("url")
                    && Uri.TryCreate(data["url"] as string,UriKind.Absolute,out uri)
                    && uri.Scheme=="https" && uri.IsDefaultPort && uri.UserInfo=="") return uri.AbsoluteUri;
            }
        } catch {}
        return null;
    }
    void Finish(int code) {
        if (IsDisposed || Disposing) return;
        result = code;
        Close();
    }
    internal SiteDownload(string page, string folder, long limit) {
        Text = "ViceHub | Waiting for GTA6-Mods to start your download";
        Width = 850; Height = 730; StartPosition = FormStartPosition.CenterScreen;
        browser.Dock = DockStyle.Fill;
        browser.CreationProperties = new CoreWebView2CreationProperties {
            UserDataFolder = Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"data","site-webview")
        };
        Controls.Add(browser);
        var banner = new Label { Dock=DockStyle.Top, Height=65,
            BackColor=System.Drawing.Color.FromArgb(19,24,33), ForeColor=System.Drawing.Color.White,
            TextAlign=System.Drawing.ContentAlignment.MiddleCenter,
            Font=new System.Drawing.Font("Segoe UI",11),
            Text="Complete any verification below. ViceHub will download and import the mod automatically." };
        Controls.Add(banner);
        browser.ZoomFactor=0.9;
        if (!allowed(page)) throw new ArgumentException("Invalid download page.");
        timer.Tick += delegate { Finish(2); };
        FormClosing += delegate {
            timer.Stop();
            if (active != null && active.State == CoreWebView2DownloadState.InProgress) active.Cancel();
        };
        Shown += async delegate {
            timer.Start();
            try {
                await browser.EnsureCoreWebView2Async(null);
                var web = browser.CoreWebView2;
                // This isolated view has no host message handlers or exposed host objects.
                Task<string> storage=null;
                string selected=new Uri(page).AbsolutePath.TrimEnd('/').Replace("/telechargement/","/download/");
                web.WebResourceResponseReceived += (s,e)=>{
                    if(e.Request.Method!="POST" || !allowed(e.Request.Uri))return;
                    var uri=new Uri(e.Request.Uri);
                    if(uri.AbsolutePath.TrimEnd('/').Replace("/telechargement/","/download/")==selected
                        && uri.Query=="?download_prepare=1" && e.Response.StatusCode==200)
                        storage=ReadStorageUrl(e.Response);
                };
                web.Settings.AreHostObjectsAllowed = false;
                web.NewWindowRequested += (s,e) => e.Handled = true;
                web.PermissionRequested += (s,e) => e.State = CoreWebView2PermissionState.Deny;
                web.NavigationStarting += async (s,e) => {
                    Uri uri;
                    if(!Uri.TryCreate(e.Uri,UriKind.Absolute,out uri)){e.Cancel=true;return;}
                    if(allowed(e.Uri) && uri.AbsolutePath.TrimEnd('/').Replace("/telechargement/","/download/")==selected)return;
                    if(storage==null){e.Cancel=true;return;}
                    if(storage.IsCompleted){e.Cancel=uri.AbsoluteUri!=storage.Result;return;}
                    e.Cancel=true;
                    if(uri.AbsoluteUri==await storage && !IsDisposed)
                        BeginInvoke(new Action(()=>web.Navigate(uri.AbsoluteUri)));
                };
                web.DOMContentLoaded += async (s,e) => {
                    try {
                        await web.ExecuteScriptAsync(@"(()=>{
                          const slot=document.getElementById('gta6-download-turnstile');
                          if(!slot)return;
                          const watch=new ResizeObserver(()=>{
                            if(slot.getBoundingClientRect().height>20){
                              slot.scrollIntoView({block:'center'});
                              watch.disconnect();
                            }
                          });
                          watch.observe(slot);
                        })()");
                    } catch {}
                };
                web.DownloadStarting += (s,e) => {
                    var op = e.DownloadOperation;
                    if (active != null || !(allowed(op.Uri) || (storage!=null && storage.Status==TaskStatus.RanToCompletion && storage.Result==op.Uri)) || op.TotalBytesToReceive > (ulong)limit) {
                        e.Cancel = true;
                        if (active == null) BeginInvoke(new Action(()=>Finish(3)));
                        return;
                    }
                    active = op;
                    e.ResultFilePath = Path.Combine(folder,"package.zip");
                    e.Handled = true;
                    timer.Stop();
                    banner.Text = "Downloading your mod. ViceHub will close this window when finished.";
                    op.BytesReceivedChanged += delegate {
                        if (op.BytesReceived > limit) op.Cancel();
                        else Text = "ViceHub | Downloading " + (op.BytesReceived / 1024) + " KB";
                    };
                    op.StateChanged += delegate {
                        if (!IsDisposed && !Disposing && op.State != CoreWebView2DownloadState.InProgress) {
                            int code = op.State == CoreWebView2DownloadState.Completed ? 0 : 4;
                            BeginInvoke(new Action(()=>Finish(code)));
                        }
                    };
                };
                web.Navigate(page);
            } catch { Finish(5); }
        };
    }
    internal int Result { get { return result; } }
    [STAThread] static int Main(string[] args) {
        Application.EnableVisualStyles();
        if (args.Length != 3 || !Path.IsPathRooted(args[1])) return 6;
        using (var form = new SiteDownload(args[0],args[1],long.Parse(args[2]))) {
            if (!form.allowed(args[0]) || File.Exists(Path.Combine(args[1],"package.zip"))) return 6;
            Application.Run(form);
            return form.result;
        }
    }
}
