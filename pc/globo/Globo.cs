// Globo di Skynet sul desktop: doppio clic apre Skynet, l'interruttore sotto accende e spegne la parte sul PC.
using System; using System.Diagnostics; using System.Drawing; using System.Drawing.Drawing2D; using System.Drawing.Imaging; using System.IO; using System.Linq; using System.Net; using System.Text.RegularExpressions; using System.Collections.Generic;
using System.Net.NetworkInformation; using System.Runtime.InteropServices; using System.Threading; using System.Windows.Forms;
class Globo : Form {
  const int L = 132, H = 152, N = 120, COL = 12;
  [StructLayout(LayoutKind.Sequential)] struct P { public int X, Y; public P(int x, int y) { X = x; Y = y; } }
  [StructLayout(LayoutKind.Sequential)] struct R { public int A, B, C, D; }
  [StructLayout(LayoutKind.Sequential, Pack = 1)] struct BF { public byte Op, Fl, Al, Fo; }
  [DllImport("user32.dll")] static extern bool UpdateLayeredWindow(IntPtr h, IntPtr d, ref P pos, ref P dim, IntPtr s, ref P da, int k, ref BF b, int f);
  [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr h); [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr h, IntPtr d);
  [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr d); [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr d, IntPtr o);
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware(); [DllImport("user32.dll")] static extern IntPtr FindWindow(string c, string n);
  [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] static extern IntPtr SetWindowLongPtr(IntPtr h, int i, IntPtr v);
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr dopo, int x, int y, int w, int a, uint f);
  [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(P p); [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint f);
  static readonly string Casa = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "skynet-pc"), Posto = Path.Combine(Casa, "globo", "posizione.txt");
  [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr o);
  static readonly Dictionary<string, Color> Tinte = new Dictionary<string, Color> { { "serena", Color.FromArgb(255, 59, 48) }, { "felice", Color.FromArgb(255, 154, 46) }, { "curiosa", Color.FromArgb(47, 184, 240) }, { "infastidita", Color.FromArgb(255, 31, 20) }, { "spaventata", Color.FromArgb(169, 155, 232) }, { "triste", Color.FromArgb(84, 104, 255) }, { "assonnata", Color.FromArgb(154, 98, 201) } };
  IntPtr[] acceso = new IntPtr[N]; string umore = "serena"; int chiede; DateTime chiesto = DateTime.MinValue; readonly IntPtr[] cambio = new IntPtr[2]; IntPtr spento, dc = CreateCompatibleDC(IntPtr.Zero);
  readonly System.Windows.Forms.Timer giro = new System.Windows.Forms.Timer { Interval = 66 }, guarda = new System.Windows.Forms.Timer { Interval = 1000 };
  int n; bool on, voluto, apri, scoperto = true; DateTime scade = DateTime.MinValue; Point preso; bool trascina, mosso;
  bool Cambia { get { return DateTime.Now < scade; } }
  protected override CreateParams CreateParams { get { var c = base.CreateParams; c.ExStyle |= 0x80000 | 0x80 | 0x08000000; return c; } }   // trasparente, fuori da Alt+Tab, non ruba il focus
  protected override bool ShowWithoutActivation { get { return true; } }
  Globo() {
    Text = "Skynet globo"; FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; StartPosition = FormStartPosition.Manual; Size = new Size(L, H);
    var w = Screen.PrimaryScreen.WorkingArea; Location = new Point(w.Right - L - 24, w.Top + 24);
    try { var p = File.ReadAllText(Posto).Split(','); var q = new Rectangle(int.Parse(p[0]), int.Parse(p[1]), L, H); if (Screen.AllScreens.Any(s => s.WorkingArea.Contains(q))) Location = q.Location; } catch { }
    using (var a = new Bitmap(Path.Combine(Casa, "globo", "fotogrammi.png"))) {
      acceso = Fotogrammi("serena");
      spento = Disegna(a, 0, 0, "SPENTA", false, Color.Gray); cambio[0] = Disegna(a, 0, 2, "ACCENDO", true, Color.Gray); cambio[1] = Disegna(a, 0, 2, "SPENGO", false, Color.Gray);
    }
    var m = new ContextMenuStrip(); m.Items.Add("Apri Skynet", null, (s, e) => Apri()); var v = m.Items.Add("", null, (s, e) => Commuta());
    m.Opening += (s, e) => { v.Text = on ? "Spegni Skynet sul PC" : "Accendi Skynet sul PC"; v.Enabled = !Cambia; }; ContextMenuStrip = m;
    giro.Tick += (s, e) => { n = (n + 1) % N; Mostra(); }; guarda.Tick += (s, e) => Controlla();
  }
  static IntPtr[] Fotogrammi(string u) {
    var l = new IntPtr[N]; using (var a = new Bitmap(Path.Combine(Casa, "globo", u == "serena" ? "fotogrammi.png" : "fotogrammi-" + u + ".png"))) for (int i = 0; i < N; i++) l[i] = Disegna(a, i, 1, "ACCESA", true, Tinte[u]); return l;
  }
  // l'umore è quello di Skynet: lo dice il pannello sul PC. Pannello chiuso = serena. Si tengono in memoria solo i fotogrammi dell'umore di adesso
  void ChiediUmore() {
    if (DateTime.Now < chiesto.AddSeconds(3) || Interlocked.Exchange(ref chiede, 1) == 1) return; chiesto = DateTime.Now; var ora = umore;
    ThreadPool.QueueUserWorkItem(x => {
      try {
        string u = "serena";
        try { var r = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:8790/umore"); r.Proxy = null; r.Timeout = r.ReadWriteTimeout = 1500; using (var p = r.GetResponse()) using (var t = new StreamReader(p.GetResponseStream())) { var m = Regex.Match(t.ReadToEnd(), "\"umore\": *\"([a-z]+)\""); if (m.Success && Tinte.ContainsKey(m.Groups[1].Value)) u = m.Groups[1].Value; } } catch (WebException) { }
        if (u != ora) { var l = Fotogrammi(u); BeginInvoke((Action)(() => { var v = acceso; acceso = l; umore = u; Mostra(); foreach (var h in v) DeleteObject(h); })); }
      } catch { } finally { Interlocked.Exchange(ref chiede, 0); }
    });
  }
  static IntPtr Disegna(Bitmap atlante, int i, int modo, string scritta, bool levetta, Color tinta) {
    using (var b = new Bitmap(L, H, PixelFormat.Format32bppPArgb)) using (var g = Graphics.FromImage(b)) using (var ia = new ImageAttributes()) {
      g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
      using (var f = new SolidBrush(Color.FromArgb(modo == 0 ? 90 : 120, 6, 2, 4))) g.FillEllipse(f, 18, 18, 96, 96);          // fondo scuro: si vede su ogni sfondo e si clicca ovunque
      if (modo != 1) { float k = modo == 0 ? .5f : .75f; ia.SetColorMatrix(new ColorMatrix(new[] { new[] { .33f * k, .33f * k, .33f * k, 0, 0 }, new[] { .33f * k, .33f * k, .33f * k, 0, 0 }, new[] { .33f * k, .33f * k, .33f * k, 0, 0 }, new[] { 0, 0, 0, .8f, 0 }, new[] { 0f, 0, 0, 0, 1 } })); }
      g.DrawImage(atlante, new Rectangle(0, 0, L, L), i % COL * L, i / COL * L, L, L, GraphicsUnit.Pixel, ia);
      var c = modo == 1 ? tinta : modo == 2 ? Color.FromArgb(255, 170, 160) : Color.FromArgb(150, 150, 150);
      using (var p = new GraphicsPath()) { p.AddArc(14, 122, 22, 22, 90, 180); p.AddArc(96, 122, 22, 22, 270, 180); p.CloseFigure(); using (var f = new SolidBrush(Color.FromArgb(225, 20, 4, 6))) g.FillPath(f, p); using (var q = new Pen(c, 1.4f)) g.DrawPath(q, p); }
      using (var f = new SolidBrush(c)) { g.FillEllipse(f, levetta ? 99 : 17, 125, 16, 16);
        using (var t = new Font("Segoe UI", 11, FontStyle.Bold, GraphicsUnit.Pixel)) using (var s = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center }) using (var bianco = new SolidBrush(Color.White)) g.DrawString(scritta, t, bianco, new RectangleF(levetta ? 16 : 34, 122, 82, 23), s); }
      return b.GetHbitmap(Color.FromArgb(0));
    }
  }
  void Mostra() {
    var vecchio = SelectObject(dc, Cambia ? cambio[voluto ? 0 : 1] : on ? acceso[n] : spento); P pos = new P(Left, Top), dim = new P(L, H), da = new P(0, 0); var b = new BF { Al = 255, Fo = 1 };
    UpdateLayeredWindow(Handle, IntPtr.Zero, ref pos, ref dim, dc, ref da, 0, ref b, 2); SelectObject(dc, vecchio);
  }
  static bool Visibile(IntPtr h, int x, int y) { return GetAncestor(WindowFromPoint(new P(x, y)), 2) == h; }
  void Controlla() {
    var porte = IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners(); bool testa = porte.Any(p => p.Port == 11434), udito = porte.Any(p => p.Port == 10300);
    if (Cambia && (voluto ? testa && udito : !testa && !udito)) { scade = DateTime.MinValue; if (voluto && apri) Pannello(); apri = false; }
    bool prima = on; on = testa || udito;
    scoperto = Visibile(Handle, Left + 66, Top + 66) || Visibile(Handle, Left + 40, Top + 133) || Visibile(Handle, Left + 90, Top + 40);   // coperto da una finestra o da un gioco: non disegna
    if (on && scoperto && !Cambia) ChiediUmore(); giro.Enabled = on && scoperto && !Cambia; if (!giro.Enabled || prima != on) Mostra();
    guarda.Interval = Cambia ? 500 : 1000;
  }
  void Commuta() {
    if (Cambia) return; voluto = !on; scade = DateTime.Now.AddSeconds(60); giro.Stop(); Mostra(); guarda.Interval = 500;
    Process.Start(new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -File \"" + Path.Combine(Casa, "globo", "interruttore.ps1") + "\" " + (voluto ? "accendi" : "spegni")) { CreateNoWindow = true, UseShellExecute = false });
  }
  static void Pannello() { Process.Start("wscript.exe", "\"" + Path.Combine(Casa, "avvia-pannello.vbs") + "\""); }
  void Apri() { if (Cambia) { if (voluto) apri = true; } else if (on) Pannello(); else { apri = true; Commuta(); } }
  protected override void OnShown(EventArgs e) {
    base.OnShown(e); SetWindowLongPtr(Handle, -8, FindWindow("Progman", null));      // legato al desktop: resta anche con Win+D
    SetWindowPos(Handle, new IntPtr(1), 0, 0, 0, 0, 0x13); Controlla(); Mostra(); guarda.Start();
  }
  protected override void OnMouseDown(MouseEventArgs e) { if (e.Button == MouseButtons.Left) { preso = e.Location; trascina = true; mosso = false; } }
  protected override void OnMouseMove(MouseEventArgs e) { if (!trascina) return; if (!mosso && Math.Abs(e.X - preso.X) + Math.Abs(e.Y - preso.Y) < 6) return; mosso = true; Location = new Point(Left + e.X - preso.X, Top + e.Y - preso.Y); Mostra(); }
  protected override void OnMouseUp(MouseEventArgs e) {
    if (e.Button != MouseButtons.Left) return; trascina = false; SetWindowPos(Handle, new IntPtr(1), 0, 0, 0, 0, 0x13);
    if (mosso) { try { File.WriteAllText(Posto, Left + "," + Top); } catch { } } else if (e.Y >= 120) Commuta();
  }
  protected override void OnMouseDoubleClick(MouseEventArgs e) { if (e.Button == MouseButtons.Left && e.Y < 120) Apri(); }
  [STAThread] static void Main() { bool primo; using (new Mutex(true, "SkynetGlobo", out primo)) { if (!primo) return; SetProcessDPIAware(); Application.EnableVisualStyles(); Application.Run(new Globo()); } }
}
