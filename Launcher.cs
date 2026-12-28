using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using System.Runtime.InteropServices;
[assembly: AssemblyProduct("Amber Trail")]
[assembly: AssemblyFileVersion("__BASE__.0")]
class Launcher {
    const string key=@"__PUBLIC__";
    const string root=@"__FEED__";
    const string baseline="__BASE__";
    const string baseHash="__HASH__";
    static string folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"AmberTrail","Updates");
    static string latest=Path.Combine(folder,"current.txt");
    static string path(string v){return Path.Combine(folder,"AmberTrail-"+v+".exe");}
    static string hash(string file){
        using(var sha=SHA256.Create())
        using(var f=File.OpenRead(file))return BitConverter.ToString(sha.ComputeHash(f)).Replace("-","");
    }
    static void note(string text){
        try {File.WriteAllText(Path.Combine(folder,"notice.txt"),text);}catch(IOException){}
    }
    static void replace(string part,string file){
        if(File.Exists(file))File.Replace(part,file,null);else File.Move(part,file);
    }
    static void save(string file,string text){
        File.WriteAllText(file+".part",text);replace(file+".part",file);
    }
    static string[] verify(string manifest){
        if(manifest.Length>2048)throw new InvalidDataException();
        string[] a=manifest.Split('|');
        if(a.Length!=3||new Version(a[0]).ToString(3)!=a[0]||a[1].Length!=64)throw new InvalidDataException();
        using(var rsa=new RSACryptoServiceProvider(new CspParameters(24))){
            rsa.PersistKeyInCsp=false;
            rsa.FromXmlString(key);
            if(!rsa.VerifyData(Encoding.ASCII.GetBytes(a[0]+"|"+a[1]),"SHA256",Convert.FromBase64String(a[2])))
                throw new InvalidDataException("Update signature invalid");
        }
        return a;
    }
    static bool newer(string a,string b){return new Version(a)>new Version(b);}
    static string current(){
        try {
            var a=verify(File.ReadAllText(latest));
            if(newer(a[0],baseline)&&hash(path(a[0]))==a[1])return a[0];
        }catch(Exception){}
        string exe=path(baseline);
        if(!File.Exists(exe)||hash(exe)!=baseHash){
            using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream("app"))
            using(var output=File.Create(exe+".part"))input.CopyTo(output);
            if(hash(exe+".part")!=baseHash)throw new InvalidDataException("Embedded build is damaged.");
            replace(exe+".part",exe);
        }
        return baseline;
    }
    static string read(string feed,string file,Stream target){
        if(feed.StartsWith("https://",StringComparison.OrdinalIgnoreCase)){
            var req=(System.Net.HttpWebRequest)System.Net.WebRequest.Create(feed.TrimEnd('/')+"/"+file);
            req.AllowAutoRedirect=false;req.Timeout=8000;req.ReadWriteTimeout=15000;
            using(var response=(System.Net.HttpWebResponse)req.GetResponse()){
                if(response.StatusCode!=System.Net.HttpStatusCode.OK)throw new IOException();
                using(var s=response.GetResponseStream())return copy(s,target);
            }
        }
        using(var s=File.OpenRead(Path.Combine(feed,file)))return copy(s,target);
    }
    static string copy(Stream input,Stream target){
        if(target==null){
            using(var sr=new StreamReader(input)){
                char[] buf=new char[2049];int n=sr.ReadBlock(buf,0,buf.Length);return new string(buf,0,n);
            }
        }
        byte[] bytes=new byte[81920];int readCount;long nbytes=0;
        while((readCount=input.Read(bytes,0,bytes.Length))>0){
            nbytes+=readCount;if(nbytes>300000000)throw new IOException();
            target.Write(bytes,0,readCount);
        }
        return null;
    }
    static string check(string installed){
        try{
            string feed=root;
            string cfg=Path.Combine(folder,"https-feed.txt");
            if(File.Exists(cfg)){
                string url=File.ReadAllText(cfg).Trim();
                if(!url.StartsWith("https://",StringComparison.OrdinalIgnoreCase))throw new IOException();
                feed=url;
            }
            string manifest=read(feed,"latest.txt",null);
            var a=verify(manifest);
            if(!newer(a[0],installed)){note("Up to date  ·  "+installed);return installed;}
            if(File.Exists(Path.Combine(folder,"failed-"+a[0]))){note("Update failed  ·  using "+installed);return installed;}
            note("Installing "+a[0]+"…");
            string file=path(a[0]);
            using(var s=File.Create(file+".part"))read(feed,Path.GetFileName(file),s);
            if(hash(file+".part")!=a[1])throw new InvalidDataException();
            replace(file+".part",file);save(latest,manifest);
            note("Update ready  ·  "+a[0]+" on restart");
            return a[0];
        }catch(Exception){note("Updates unavailable  ·  "+installed);return installed;}
    }
    [DllImport("user32.dll")]static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")]static extern bool ShowWindow(IntPtr h,int n);
    static void focus(){
        foreach(var p in Process.GetProcessesByName("AmberTrail-"+current())){
            if(p.MainWindowHandle!=IntPtr.Zero && p.MainWindowTitle.StartsWith("Amber Trail")){
                ShowWindow(p.MainWindowHandle,9);SetForegroundWindow(p.MainWindowHandle);return;
            }
        }
    }
    static bool launch(string version,string args){
        string ready=Path.Combine(folder,"ready-"+version);
        if(File.Exists(ready))File.Delete(ready);
        var start=new ProcessStartInfo(path(version),args);
        start.UseShellExecute=false;
        start.WorkingDirectory=folder;start.EnvironmentVariables["AMBER_MANAGED"]="1";
        using(var child=Process.Start(start)){
            string staged=version;
            while(!child.WaitForExit(30000)){
                if(staged==version)staged=check(version);
            }
            return child.ExitCode==0||File.Exists(ready);
        }
    }
    [STAThread]static void Main(string[] args){
        bool first;
        using(var guard=new Mutex(true,@"Local\AmberTrailReleaseManager",out first)){
            if(!first){focus();return;}
            try{
                Directory.CreateDirectory(folder);
                string old=current();
                string version=check(old);
                if(version!=old)note("Updated to "+version);
                string flags=Array.IndexOf(args,"--pine")>=0?"--pine":"";
                if(!launch(version,flags)&&version!=baseline){
                    save(Path.Combine(folder,"failed-"+version),"Startup failed");
                    if(File.Exists(latest))File.Delete(latest);
                    note("Recovered built-in version");launch(current(),flags);
                }
            }catch(Exception ex){MessageBox.Show(ex.Message,"Amber Trail",MessageBoxButtons.OK,MessageBoxIcon.Error);}
        }
    }
}

