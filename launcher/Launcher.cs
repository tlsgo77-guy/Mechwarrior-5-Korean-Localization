// MechWarrior 5: Mercenaries language-select launcher.
// The game keeps its language in GameUserSettings.ini (LanguageCulture=xx) and loads mods that
// are enabled in MW5Mercs\Mods\modlist.json. This launcher writes both and starts the game:
//   Korean          LanguageCulture=ko-KR, mod MW5KR enabled (Korean table + Hangul fonts)
//   other languages LanguageCulture=<id>,  mod MW5KR disabled (the game's own fonts)
// The game is started through Steam ("-applaunch 784080"), falling back to MechWarrior.exe.
//
// [업데이트]: asks GitHub for the latest release of this project and, if it is newer than the installed mod
// and the user agrees, downloads the release package and replaces the files of the mod
// (MW5Mercs\Mods\MW5KR: the pak, mod.json, the font's terms, table-version.txt).
// The launcher itself and the game's files are never replaced; see class Updater.
// When the window opens the launcher asks GitHub once, in the background, which release is the latest and
// colours the button if it is newer than the installed mod. Nothing is downloaded or changed by that.
// A launcher newer than this one is told in a line at the bottom of the window (see Updater.NewerLauncher):
// the button does not replace the launcher, install.cmd of the release package does.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("MechWarrior 5 Korean Launcher")]
[assembly: AssemblyProduct("MechWarrior5-KR")]
// The launcher's own version: raised only when the launcher changes (the mod's version is in mod.json).
// An update by the button leaves the launcher as it is and says so when the package carries a newer one.
[assembly: AssemblyVersion("1.1.3.0")]

namespace MW5KRLauncher
{
    static class Program
    {
        public const string SteamAppId = "784080";
        public const string ModName = "MW5KR";
        public const string Korean = "ko-KR";
        public const string GameProcess = "MechWarrior-Win64-Shipping";
        const string SettingsSection = "[/Script/MechWarrior.MWSavedGameUserSettings]";

        // culture ids are the folder names under Content\Localization\Game in the game's pak
        public static readonly string[][] Languages =
        {
            new[] { "ko-KR", "한국어" },
            new[] { "en", "English" },
            new[] { "de-DE", "Deutsch" },
            new[] { "fr-FR", "Français" },
            new[] { "es-419", "Español (Latinoamérica)" },
            new[] { "ru-RU", "Русский" },
            new[] { "ja-JP", "日本語" },
            new[] { "zh-Hans", "简体中文" },
        };

        public static string GameDir { get { return Path.GetDirectoryName(Application.ExecutablePath); } }
        public static string ModsDir { get { return Path.Combine(GameDir, @"MW5Mercs\Mods"); } }
        public static string ModDir { get { return Path.Combine(ModsDir, ModName); } }
        public static string ModPak { get { return Path.Combine(ModDir, @"Paks\" + ModName + ".pak"); } }
        public static string ModList { get { return Path.Combine(ModsDir, "modlist.json"); } }
        public static string SettingsPath
        {
            get
            {
                return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    @"MW5Mercs\Saved\Config\WindowsNoEditor\GameUserSettings.ini");
            }
        }

        [STAThread]
        static int Main(string[] args)
        {
            // Test and install hooks (no window): --set <id> applies a choice, --get prints the current one.
            if (args.Length == 2 && args[0] == "--set") { return Apply(args[1]) == null ? 0 : 1; }
            if (args.Length == 1 && args[0] == "--get") { Console.WriteLine(ReadChoice()); return 0; }
            // --check-update prints the installed and the latest version; --update does what the button does
            // without asking; --update-from <zip> installs the mod from a release package that is already here.
            if (args.Length == 1 && (args[0] == "--check-update" || args[0] == "--update")) return Updater.CommandLine(args[0] == "--update", null);
            if (args.Length == 2 && args[0] == "--update-from") return Updater.CommandLine(true, args[1]);
            Updater.Recover();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
            return 0;
        }

        // The game writes the file as UTF-16 with a byte order mark when it holds non-ASCII text,
        // otherwise as plain bytes; it is read and written back the same way.
        static string ReadSettings(out Encoding encoding)
        {
            byte[] raw = File.ReadAllBytes(SettingsPath);
            if (raw.Length >= 2 && raw[0] == 0xFF && raw[1] == 0xFE)
            {
                encoding = new UnicodeEncoding(false, true);
                return encoding.GetString(raw, 2, raw.Length - 2);
            }
            encoding = Encoding.GetEncoding(28591);
            return encoding.GetString(raw);
        }

        static void WriteSettings(string text, Encoding encoding)
        {
            byte[] body = encoding.GetBytes(text);
            byte[] bom = encoding.GetPreamble();
            byte[] all = new byte[bom.Length + body.Length];
            bom.CopyTo(all, 0);
            body.CopyTo(all, bom.Length);
            File.WriteAllBytes(SettingsPath, all);
        }

        static readonly Regex LanguageLine = new Regex(@"^LanguageCulture=(.*?)\r?$", RegexOptions.Multiline);

        public static string ReadChoice()
        {
            try
            {
                if (File.Exists(SettingsPath))
                {
                    Encoding encoding;
                    Match m = LanguageLine.Match(ReadSettings(out encoding));
                    if (m.Success)
                    {
                        string id = m.Groups[1].Value.Trim();
                        foreach (string[] language in Languages) if (language[0] == id) return id;
                        if (id.StartsWith("en")) return "en";
                    }
                }
            }
            catch { }
            return Korean;
        }

        static void SetLanguage(string id)
        {
            string line = "LanguageCulture=" + id;
            if (!File.Exists(SettingsPath))
            {
                // never started: the game fills in everything else on its first run
                Directory.CreateDirectory(Path.GetDirectoryName(SettingsPath));
                File.WriteAllText(SettingsPath, SettingsSection + "\r\n" + line + "\r\n", new ASCIIEncoding());
                return;
            }
            Encoding encoding;
            string text = ReadSettings(out encoding);
            string changed;
            if (LanguageLine.IsMatch(text))
                changed = LanguageLine.Replace(text, m => line + (m.Value.EndsWith("\r") ? "\r" : ""), 1);
            else if (text.Contains(SettingsSection))
                changed = text.Replace(SettingsSection, SettingsSection + "\r\n" + line);
            else
                changed = text.TrimEnd('\r', '\n') + "\r\n\r\n" + SettingsSection + "\r\n" + line + "\r\n";
            if (changed != text) WriteSettings(changed, encoding);
        }

        static string ModEntry(bool enabled)
        {
            // the form the game itself writes; with cachedPakPaths present the pak is loaded on the next start
            // (without it the game only fills the list in and needs one more restart)
            return "\"" + ModName + "\":\r\n\t\t{\r\n\t\t\t\"bEnabled\": " + (enabled ? "true" : "false") +
                ",\r\n\t\t\t\"cachedPakPaths\": [\r\n\t\t\t\t\"../../../MW5Mercs/Mods/" + ModName + "/Paks/" + ModName +
                ".pak\"\r\n\t\t\t],\r\n\t\t\t\"defaultLoadOrder\": 0\r\n\t\t}";
        }

        public static Version LauncherVersion { get { return Assembly.GetExecutingAssembly().GetName().Version; } }

        public static string GameVersion()
        {
            try
            {
                string xml = File.ReadAllText(Path.Combine(GameDir, "game_info.xml"));
                Match m = Regex.Match(xml, "Game Version=\"([^\"]+)\"");
                if (m.Success) return m.Groups[1].Value;
            }
            catch { }
            return "";
        }

        // Turns the mod on or off in the game's mod list without touching the entries of other mods.
        static void SetModEnabled(bool enabled)
        {
            Directory.CreateDirectory(ModsDir);
            string text = File.Exists(ModList) ? File.ReadAllText(ModList) : "";
            string changed;
            Regex entry = new Regex("\"" + ModName + "\"\\s*:\\s*\\{[^{}]*\\}");
            Regex status = new Regex("\"modStatus\"\\s*:\\s*\\{");
            if (entry.IsMatch(text))
                changed = entry.Replace(text, m => ModEntry(enabled), 1);
            else if (status.IsMatch(text))
            {
                Match m = status.Match(text);
                int after = m.Index + m.Length;
                bool empty = text.Substring(after).TrimStart().StartsWith("}");
                changed = text.Substring(0, after) + "\r\n\t\t" + ModEntry(enabled) + (empty ? "\r\n\t" : ",") +
                    (empty ? text.Substring(after).TrimStart() : text.Substring(after));
            }
            else
                changed = "{\r\n\t\"gameVersion\": \"" + GameVersion() + "\",\r\n\t\"modStatus\":\r\n\t{\r\n\t\t" +
                    ModEntry(enabled) + "\r\n\t}\r\n}";
            if (changed != text) File.WriteAllText(ModList, changed, new UTF8Encoding(false));
        }

        // Applies the language choice. Returns null on success, otherwise an error text.
        public static string Apply(string id)
        {
            try
            {
                bool known = false;
                foreach (string[] language in Languages) if (language[0] == id) known = true;
                if (!known) return "알 수 없는 언어: " + id;
                bool korean = id == Korean;
                if (korean && !File.Exists(ModPak))
                    return "한국어 모드가 설치되어 있지 않습니다. install.ps1 을 먼저 실행하세요.\n" + ModPak;
                if (File.Exists(ModPak) || File.Exists(ModList)) SetModEnabled(korean && File.Exists(ModPak));
                SetLanguage(id);
                return null;
            }
            catch (Exception e) { return e.Message; }
        }

        public static bool GameIsRunning()
        {
            try { return Process.GetProcessesByName(GameProcess).Length > 0; } catch { return false; }
        }

        public static string StartGame()
        {
            try
            {
                string steam = null;
                using (RegistryKey key = Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam"))
                {
                    if (key != null) steam = key.GetValue("SteamExe") as string;
                }
                if (!string.IsNullOrEmpty(steam) && File.Exists(steam))
                {
                    Process.Start(new ProcessStartInfo(steam, "-applaunch " + SteamAppId) { UseShellExecute = false });
                    return null;
                }
            }
            catch { /* fall through to the direct start */ }
            try
            {
                string exe = Path.Combine(GameDir, "MechWarrior.exe");
                if (!File.Exists(exe)) return "MechWarrior.exe 를 찾을 수 없습니다: " + exe;
                Process.Start(new ProcessStartInfo(exe) { WorkingDirectory = GameDir, UseShellExecute = false });
                return null;
            }
            catch (Exception e) { return e.Message; }
        }
    }

    sealed class UpdateException : Exception
    {
        public UpdateException(string message) : base(message) { }
    }

    sealed class ReleaseInfo
    {
        public Version Version;
        public string AssetName, Url, Sha256;
        public long Size;
        public Version Launcher;                    // the launcher in that release, as its notes name it (null: not named)
    }

    sealed class UpdateResult
    {
        public Version Version;
        public string PackageGameVersion = "";      // the game version the package's table was built for
        public Version PackageLauncher;             // the launcher in the package (null: not read)
    }

    // Replaces the files of the installed mod by those of a release package of this project.
    // What is trusted: the release of the repository below, fetched over https from github.com. The package
    // must have the size and the SHA-256 that GitHub reports for it, and only the files named in Apply are
    // taken out of it, each to a fixed place inside MW5Mercs\Mods\MW5KR. Nothing is run from the package.
    static class Updater
    {
        public const string Repository = "tlsgo77-guy/Mechwarrior-5-Korean-Localization";
        public const string ReleasesPage = "https://github.com/" + Repository + "/releases/latest";
        const string LatestApi = "https://api.github.com/repos/" + Repository + "/releases/latest";
        const string DownloadPrefix = "https://github.com/" + Repository + "/releases/download/";
        const long MaxPackage = 200L * 1024 * 1024;
        static readonly Regex PackageName = new Regex(@"^MW5-KR-(\d+\.\d+\.\d+)\.zip$");
        static readonly Regex VersionField = new Regex("\"version\"\\s*:\\s*\"([^\"]+)\"");
        static readonly Regex GameVersionField = new Regex("\"gameVersion\"\\s*:\\s*\"([^\"]+)\"");
        // The notes of a release name the launcher in its package in a line that GitHub does not show:
        //   <!-- launcher: 1.2.0 -->
        // (tools/package.py prints the line). Without it a newer launcher is only known once the package is here.
        static readonly Regex LauncherInNotesField = new Regex(@"<!--\s*launcher:\s*(\d+\.\d+\.\d+)\s*-->");
        static readonly Regex LauncherRecordedField = new Regex(@"^launcher:\s*(\d+\.\d+\.\d+)\s*$", RegexOptions.Multiline);

        static string ModJson { get { return Path.Combine(Program.ModDir, "mod.json"); } }
        static string VersionNote { get { return Path.Combine(Program.ModDir, "table-version.txt"); } }
        static string TempDir { get { return Path.Combine(Path.GetTempPath(), "MW5KR-update"); } }

        // (path in the package below its top folder, path below the mod folder, must be there)
        static readonly string[][] Files =
        {
            new[] { "build/MW5KR/Paks/MW5KR.pak", @"Paks\MW5KR.pak", "required" },
            new[] { "build/MW5KR/mod.json", "mod.json", "required" },
            new[] { "build/MW5KR/TheJamsil-LICENSE.txt", "TheJamsil-LICENSE.txt", "" },
        };

        static Version ParseVersion(string text)
        {
            Version v;
            if (text == null) return null;
            text = text.Trim();
            if (text.StartsWith("v")) text = text.Substring(1);
            return Regex.IsMatch(text, @"^\d+\.\d+\.\d+$") && Version.TryParse(text, out v) ? v : null;
        }

        public static bool ModInstalled { get { return File.Exists(Program.ModPak); } }

        static Version LauncherInNotes(string notes)
        {
            if (notes == null) return null;
            Match m = LauncherInNotesField.Match(notes);
            return m.Success ? ParseVersion(m.Groups[1].Value) : null;
        }

        // The launcher that was in the package of the last update by the button, as Apply wrote it down in
        // table-version.txt (null: nothing written; install.cmd writes none, it installs its launcher itself).
        public static Version RecordedLauncher()
        {
            try
            {
                if (!File.Exists(VersionNote)) return null;
                string text = File.ReadAllText(VersionNote, Encoding.UTF8);
                int end = text.IndexOf("\r\n\r\n", StringComparison.Ordinal);       // the head only, not the build report below it
                Match m = LauncherRecordedField.Match(end >= 0 ? text.Substring(0, end) : text);
                return m.Success ? ParseVersion(m.Groups[1].Value) : null;
            }
            catch { return null; }
        }

        static Version ThreeParts(Version v) { return new Version(v.Major, v.Minor, Math.Max(v.Build, 0)); }

        // The newest launcher known to be newer than the running one, or null. Known from: the notes of the
        // latest release (named; null when not asked or not named) and the package of the last update.
        public static Version NewerLauncher(Version named)
        {
            Version newest = RecordedLauncher();
            if (named != null && (newest == null || named > newest)) newest = named;
            return newest != null && ThreeParts(newest) > ThreeParts(Program.LauncherVersion) ? ThreeParts(newest) : null;
        }

        // What the window, the dialogs and the command line say about a newer launcher.
        public static string LauncherNotice(Version newer)
        {
            return "런처도 새 판(" + newer.ToString(3) + ")이 나왔습니다. 런처는 [업데이트]로 바뀌지 않습니다. " +
                "릴리스의 zip을 받아 install.cmd를 실행하세요.";
        }

        // The version in the installed mod.json; null when the mod is not installed or the file cannot be read.
        public static Version InstalledVersion()
        {
            try
            {
                if (!File.Exists(ModJson)) return null;
                Match m = VersionField.Match(File.ReadAllText(ModJson, Encoding.UTF8));
                return m.Success ? ParseVersion(m.Groups[1].Value) : null;
            }
            catch { return null; }
        }

        static HttpWebRequest Request(string url, int timeout = 20000)
        {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            HttpWebRequest request = (HttpWebRequest)WebRequest.Create(url);
            request.UserAgent = "MW5KRLauncher/" + Program.LauncherVersion.ToString(3);      // GitHub refuses requests without one
            request.Timeout = timeout;
            request.ReadWriteTimeout = 30000;
            request.AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Deflate;
            return request;
        }

        static string NetworkError(WebException e)
        {
            HttpWebResponse response = e.Response as HttpWebResponse;
            if (response != null && (int)response.StatusCode == 404) return "릴리스를 찾을 수 없습니다 (404).";
            if (response != null && ((int)response.StatusCode == 403 || (int)response.StatusCode == 429))
                return "GitHub가 요청을 잠시 막았습니다 (요청 횟수 제한). 조금 뒤에 다시 시도하세요.";
            return "GitHub에 연결하지 못했습니다: " + e.Message;
        }

        // Asks GitHub for the latest release (not a draft, not a pre-release) and its package.
        public static ReleaseInfo Latest(int timeout = 20000)
        {
            string json;
            try
            {
                HttpWebRequest request = Request(LatestApi, timeout);
                request.Accept = "application/vnd.github+json";
                using (WebResponse response = request.GetResponse())
                using (Stream stream = response.GetResponseStream())
                {
                    MemoryStream all = new MemoryStream();
                    byte[] buffer = new byte[16384];
                    int n;
                    while ((n = stream.Read(buffer, 0, buffer.Length)) > 0)
                    {
                        all.Write(buffer, 0, n);
                        if (all.Length > 1024 * 1024) throw new UpdateException("GitHub의 응답이 너무 큽니다.");
                    }
                    json = Encoding.UTF8.GetString(all.ToArray());
                }
            }
            catch (WebException e) { throw new UpdateException(NetworkError(e)); }
            catch (IOException e) { throw new UpdateException("GitHub에 연결하지 못했습니다: " + e.Message); }

            try
            {
                Dictionary<string, object> release = (Dictionary<string, object>)new JavaScriptSerializer().DeserializeObject(json);
                Version version = ParseVersion(release["tag_name"] as string);
                if (version == null) throw new UpdateException("릴리스의 판 번호를 읽을 수 없습니다: " + release["tag_name"]);
                foreach (object o in (IEnumerable)release["assets"])
                {
                    Dictionary<string, object> asset = (Dictionary<string, object>)o;
                    string name = asset["name"] as string ?? "";
                    Match m = PackageName.Match(name);
                    if (!m.Success || ParseVersion(m.Groups[1].Value) != version) continue;
                    string url = asset["browser_download_url"] as string ?? "";
                    string digest = asset.ContainsKey("digest") ? asset["digest"] as string ?? "" : "";
                    long size = Convert.ToInt64(asset["size"]);
                    if (!url.StartsWith(DownloadPrefix, StringComparison.Ordinal))
                        throw new UpdateException("릴리스 파일의 주소가 이 프로젝트의 것이 아닙니다: " + url);
                    if (!Regex.IsMatch(digest, "^sha256:[0-9a-f]{64}$"))
                        throw new UpdateException("릴리스 파일의 해시(SHA-256)가 없어 내려받은 파일을 확인할 수 없습니다.\n릴리스 페이지에서 직접 받아 설치하세요.");
                    if (size <= 0 || size > MaxPackage) throw new UpdateException("릴리스 파일의 크기가 이상합니다: " + size);
                    return new ReleaseInfo
                    {
                        Version = version, AssetName = name, Url = url, Sha256 = digest.Substring(7), Size = size,
                        Launcher = LauncherInNotes(release.ContainsKey("body") ? release["body"] as string : null),
                    };
                }
                throw new UpdateException("릴리스 " + version + "에 MW5-KR-" + version + ".zip 이 없습니다.");
            }
            catch (UpdateException) { throw; }
            catch (Exception e) { throw new UpdateException("GitHub의 응답을 읽을 수 없습니다: " + e.Message); }
        }

        // Downloads the package into the user's temp folder and checks its size and SHA-256. Returns the path.
        public static string Download(ReleaseInfo release, Action<long, long> progress)
        {
            string path = Path.Combine(TempDir, release.AssetName);
            try
            {
                Directory.CreateDirectory(TempDir);
                if (File.Exists(path)) File.Delete(path);
                string hash;
                long total = 0;
                using (WebResponse response = Request(release.Url).GetResponse())
                {
                    // GitHub redirects to its file servers; whatever the address, it must still be https
                    if (response.ResponseUri.Scheme != Uri.UriSchemeHttps) throw new UpdateException("내려받기가 https가 아닌 주소로 넘어갔습니다: " + response.ResponseUri.Host);
                    using (Stream stream = response.GetResponseStream())
                    using (FileStream file = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None))
                    using (SHA256 sha = SHA256.Create())
                    {
                        byte[] buffer = new byte[65536];
                        int n;
                        while ((n = stream.Read(buffer, 0, buffer.Length)) > 0)
                        {
                            total += n;
                            if (total > release.Size) throw new UpdateException("내려받은 파일이 알려진 크기(" + release.Size + "바이트)보다 큽니다.");
                            file.Write(buffer, 0, n);
                            sha.TransformBlock(buffer, 0, n, null, 0);
                            if (progress != null) progress(total, release.Size);
                        }
                        sha.TransformFinalBlock(buffer, 0, 0);
                        hash = BitConverter.ToString(sha.Hash).Replace("-", "").ToLowerInvariant();
                    }
                }
                if (total != release.Size) throw new UpdateException("내려받기가 중간에 끊겼습니다 (" + total + " / " + release.Size + "바이트).");
                if (hash != release.Sha256) throw new UpdateException("내려받은 파일의 해시가 릴리스의 것과 다릅니다. 설치하지 않았습니다.");
                return path;
            }
            catch (UpdateException) { TryDelete(path); throw; }
            catch (WebException e) { TryDelete(path); throw new UpdateException(NetworkError(e)); }
            catch (Exception e) { TryDelete(path); throw new UpdateException("내려받지 못했습니다: " + e.Message); }
        }

        static void TryDelete(string path)
        {
            try { if (File.Exists(path)) File.Delete(path); } catch { }
        }

        static string ReadText(ZipArchiveEntry entry)
        {
            using (StreamReader reader = new StreamReader(entry.Open(), Encoding.UTF8)) return reader.ReadToEnd();
        }

        // Puts back what an update that was cut off left half-done: a file that was moved aside and not yet replaced.
        public static void Recover()
        {
            try
            {
                if (!Directory.Exists(Program.ModDir)) return;
                foreach (string[] f in Files)
                {
                    string target = Path.Combine(Program.ModDir, f[1]);
                    if (File.Exists(target + ".old"))
                    {
                        if (File.Exists(target)) File.Delete(target + ".old"); else File.Move(target + ".old", target);
                    }
                    TryDelete(target + ".new");
                }
            }
            catch { }
        }

        // Installs the mod from a release package. expected: the version the package must carry (null: any).
        public static UpdateResult Apply(string zipPath, Version expected)
        {
            Recover();
            if (!ModInstalled) throw new UpdateException("한국어 모드가 설치되어 있지 않습니다. 먼저 배포판의 install.cmd 로 설치하세요.");
            if (Program.GameIsRunning()) throw new UpdateException("MechWarrior 5 가 실행 중입니다. 게임을 종료한 뒤 다시 시도하세요.");
            UpdateResult result = new UpdateResult();
            List<string> staged = new List<string>();       // target paths whose new file is written as <target>.new
            List<string[]> swapped = new List<string[]>();  // { target, "old" if a file was moved aside }
            string report = "", commit = "";
            try
            {
                using (ZipArchive zip = ZipFile.OpenRead(zipPath))
                {
                    // the one top folder of the package: MW5-KR-<version>/
                    string top = null;
                    foreach (ZipArchiveEntry e in zip.Entries)
                    {
                        if (!e.FullName.EndsWith("/" + Files[0][0], StringComparison.Ordinal)) continue;
                        if (top != null) throw new UpdateException("이 파일은 MW5-KR 배포판이 아닙니다 (pak이 둘 이상).");
                        top = e.FullName.Substring(0, e.FullName.Length - Files[0][0].Length);
                    }
                    if (top == null || !Regex.IsMatch(top, @"^MW5-KR-\d+\.\d+\.\d+/$"))
                        throw new UpdateException("이 파일은 MW5-KR 배포판이 아닙니다.");

                    ZipArchiveEntry modJson = zip.GetEntry(top + Files[1][0]);
                    if (modJson == null) throw new UpdateException("배포판에 mod.json 이 없습니다.");
                    string json = ReadText(modJson);
                    Match m = VersionField.Match(json);
                    result.Version = m.Success ? ParseVersion(m.Groups[1].Value) : null;
                    if (result.Version == null) throw new UpdateException("배포판의 mod.json 에서 판 번호를 읽을 수 없습니다.");
                    if (expected != null && result.Version != expected)
                        throw new UpdateException("배포판의 판 번호(" + result.Version + ")가 릴리스의 것(" + expected + ")과 다릅니다.");
                    m = GameVersionField.Match(json);
                    if (m.Success) result.PackageGameVersion = m.Groups[1].Value;

                    ZipArchiveEntry extra = zip.GetEntry(top + "build/report.txt");
                    if (extra != null) report = ReadText(extra);
                    extra = zip.GetEntry(top + "BUILD.txt");
                    if (extra != null)
                    {
                        m = Regex.Match(ReadText(extra), @"^commit:\s*(\S+)", RegexOptions.Multiline);
                        if (m.Success) commit = m.Groups[1].Value;
                    }
                    result.PackageLauncher = PackageLauncherVersion(zip.GetEntry(top + "bin/MW5KRLauncher.exe"));

                    // 1. every new file next to the one it replaces, as <name>.new
                    Directory.CreateDirectory(Path.GetDirectoryName(Program.ModPak));
                    foreach (string[] f in Files)
                    {
                        ZipArchiveEntry entry = zip.GetEntry(top + f[0]);
                        if (entry == null)
                        {
                            if (f[2] == "required") throw new UpdateException("배포판에 " + f[0] + " 이 없습니다.");
                            continue;
                        }
                        string target = Path.Combine(Program.ModDir, f[1]);
                        staged.Add(target);
                        using (Stream from = entry.Open())
                        using (FileStream to = new FileStream(target + ".new", FileMode.Create, FileAccess.Write, FileShare.None))
                            from.CopyTo(to);
                        if (new FileInfo(target + ".new").Length != entry.Length || entry.Length == 0)
                            throw new UpdateException("배포판에서 " + f[0] + " 을 온전히 꺼내지 못했습니다.");
                    }
                }

                // 2. swap them in; the old files stay as <name>.old until all are in place
                foreach (string target in staged)
                {
                    TryDelete(target + ".old");
                    bool had = File.Exists(target);
                    if (had) File.Move(target, target + ".old");
                    swapped.Add(new[] { target, had ? "old" : "" });
                    File.Move(target + ".new", target);
                }
            }
            catch (Exception e)
            {
                // put everything back as it was
                for (int i = swapped.Count - 1; i >= 0; i--)
                {
                    string target = swapped[i][0];
                    try
                    {
                        if (swapped[i][1] == "old")
                        {
                            if (File.Exists(target + ".old")) { TryDelete(target); File.Move(target + ".old", target); }
                        }
                        else TryDelete(target);
                    }
                    catch { }
                }
                foreach (string target in staged) TryDelete(target + ".new");
                if (e is UpdateException) throw;
                if (e is UnauthorizedAccessException)
                    throw new UpdateException("모드 폴더에 쓸 수 없습니다: " + Program.ModDir + "\n" + e.Message);
                if (e is InvalidDataException) throw new UpdateException("배포판 zip 을 읽을 수 없습니다: " + e.Message);
                throw new UpdateException("업데이트하지 못했습니다. 이전 파일을 그대로 두었습니다.\n" + e.Message);
            }
            foreach (string target in staged) TryDelete(target + ".old");

            try
            {
                // "launcher:" is read back by RecordedLauncher: the launcher that came with these files and was not installed
                File.WriteAllText(VersionNote,
                    "MW5-KR " + result.Version + "\r\ncommit: " + commit +
                    (result.PackageLauncher != null ? "\r\nlauncher: " + result.PackageLauncher.ToString(3) : "") + "\r\ninstalled: " +
                    DateTime.Now.ToString("yyyy-MM-dd HH:mm") + " (by the launcher's update)\r\n\r\n" + report, new UTF8Encoding(false));
            }
            catch { }
            return result;
        }

        // The version of the launcher in the package, read from the file's metadata; the file is not run.
        static Version PackageLauncherVersion(ZipArchiveEntry entry)
        {
            if (entry == null) return null;
            string path = Path.Combine(TempDir, "launcher-in-package.bin");
            try
            {
                Directory.CreateDirectory(TempDir);
                using (Stream from = entry.Open())
                using (FileStream to = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None)) from.CopyTo(to);
                return AssemblyName.GetAssemblyName(path).Version;
            }
            catch { return null; }
            finally { TryDelete(path); }
        }

        // What the user should know after an update, besides that it was done.
        public static string Notes(UpdateResult result)
        {
            string text = "";
            string game = Program.GameVersion();
            if (result.PackageGameVersion != "" && game != "" && result.PackageGameVersion != game)
                text += "\n\n이 판의 번역표는 게임 " + result.PackageGameVersion + "에 맞춰 만든 것이고 설치된 게임은 " + game +
                    "입니다. 영어 문장이 바뀐 줄은 영어로 보입니다.";
            if (result.PackageLauncher != null && ThreeParts(result.PackageLauncher) > ThreeParts(Program.LauncherVersion))
                text += "\n\n" + LauncherNotice(result.PackageLauncher) + "\n" + ReleasesPage;
            return text;
        }

        public static void CleanUp(string zipPath)
        {
            TryDelete(zipPath);
            try { if (Directory.Exists(TempDir) && Directory.GetFileSystemEntries(TempDir).Length == 0) Directory.Delete(TempDir); } catch { }
        }

        // --check-update, --update, --update-from <zip>: the same steps as the button, without a window.
        public static int CommandLine(bool install, string localZip)
        {
            try
            {
                Recover();
                Version installed = InstalledVersion();
                Console.WriteLine("installed: " + (installed == null ? (ModInstalled ? "unknown" : "none") : installed.ToString()));
                if (!ModInstalled) throw new UpdateException("한국어 모드가 설치되어 있지 않습니다. 먼저 배포판의 install.cmd 로 설치하세요.");
                UpdateResult result;
                if (localZip != null) result = Apply(localZip, null);
                else
                {
                    ReleaseInfo release = Latest();
                    Console.WriteLine("latest: " + release.Version + " (" + release.AssetName + ", " + release.Size + " bytes, sha256 " + release.Sha256 + ")");
                    Version newer = NewerLauncher(release.Launcher);
                    Console.WriteLine("launcher: " + Program.LauncherVersion.ToString(3) + (newer == null ? "" :
                        ", newer: " + newer.ToString(3) + " (the update does not replace the launcher; install.cmd of the release package does)"));
                    if (installed != null && release.Version <= installed) { Console.WriteLine("up to date"); return 0; }
                    if (!install) { Console.WriteLine("update available"); return 0; }
                    string zip = Download(release, null);
                    Console.WriteLine("downloaded and verified: " + zip);
                    try { result = Apply(zip, release.Version); }
                    finally { CleanUp(zip); }
                }
                Console.WriteLine("updated to " + result.Version + Notes(result).Replace("\n\n", "\n"));
                return 0;
            }
            catch (UpdateException e) { Console.WriteLine("error: " + e.Message); return 1; }
        }
    }

    sealed class MainForm : Form
    {
        readonly RadioButton[] radios;
        readonly Label status;
        readonly Label versions;
        readonly LinkLabel launcherNote;
        readonly Button play, update;
        readonly ToolTip tip = new ToolTip();
        bool busy;
        Version latest;      // the latest release GitHub told us about (null: not asked yet, or no answer)
        Version latestLauncher;      // the launcher that release names in its notes (null: not asked, or not named)

        public MainForm()
        {
            Text = "MechWarrior 5 - 언어 선택";
            Font = new Font("Malgun Gothic", 10f);
            // The sizes and places below are for 100% display scaling (96 dpi); at 125%, 150% ... the window
            // and everything in it is enlarged with the text. (Without AutoScaleDimensions nothing was enlarged
            // but the text, which was then cut off.)
            SuspendLayout();
            AutoScaleDimensions = new SizeF(96F, 96F);
            AutoScaleMode = AutoScaleMode.Dpi;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(420, 522);
            BackColor = Color.FromArgb(24, 27, 31);
            ForeColor = Color.Gainsboro;
            try { Icon = Icon.ExtractAssociatedIcon(Path.Combine(Program.GameDir, "MechWarrior.exe")); } catch { }

            Label title = new Label
            {
                Text = "MECHWARRIOR 5",
                Font = new Font("Malgun Gothic", 16f, FontStyle.Bold),
                ForeColor = Color.FromArgb(226, 74, 51),
                AutoSize = true,
                Location = new Point(18, 12),
            };
            Label sub = new Label
            {
                Text = "언어를 고르고 [게임 시작]을 누르세요.",
                AutoSize = true,
                Location = new Point(22, 60),
            };
            GroupBox box = new GroupBox
            {
                Text = "언어 / Language",
                ForeColor = Color.Gainsboro,
                Location = new Point(20, 96),
                Size = new Size(380, 280),
            };
            string last = Program.ReadChoice();
            radios = new RadioButton[Program.Languages.Length];
            for (int i = 0; i < radios.Length; i++)
            {
                radios[i] = new RadioButton
                {
                    Text = Program.Languages[i][1],
                    Tag = Program.Languages[i][0],
                    AutoSize = true,
                    Location = new Point(22, 30 + i * 30),
                    Checked = Program.Languages[i][0] == last,
                };
                radios[i].CheckedChanged += delegate { UpdateStatus(); };
                box.Controls.Add(radios[i]);
            }
            if (Array.TrueForAll(radios, r => !r.Checked)) radios[0].Checked = true;

            status = new Label
            {
                AutoSize = false,
                Location = new Point(20, 382),
                Size = new Size(380, 40),
                ForeColor = Color.FromArgb(230, 200, 90),
                Font = new Font("Malgun Gothic", 8.5f),
            };
            play = new Button
            {
                Text = "게임 시작",
                Location = new Point(20, 430),
                Size = new Size(240, 38),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(226, 74, 51),
                ForeColor = Color.White,
                Font = new Font("Malgun Gothic", 11f, FontStyle.Bold),
            };
            play.Click += delegate { Play(); };
            Button quit = new Button
            {
                Text = "종료",
                Location = new Point(272, 430),
                Size = new Size(128, 38),
                FlatStyle = FlatStyle.Flat,
                DialogResult = DialogResult.Cancel,
            };
            quit.Click += delegate { Close(); };
            versions = new Label
            {
                AutoSize = false,
                Location = new Point(20, 484),
                Size = new Size(240, 26),
                TextAlign = ContentAlignment.MiddleLeft,
                ForeColor = Color.FromArgb(150, 156, 163),
                Font = new Font("Malgun Gothic", 8.5f),
            };
            update = new Button
            {
                Text = "업데이트",
                Location = new Point(272, 480),
                Size = new Size(128, 30),
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Malgun Gothic", 9f),
            };
            update.Click += delegate { CheckForUpdate(); };
            // Below the window's usual bottom edge: shown, and the window made taller for it, only when a newer
            // launcher is known (ShowLauncherNote).
            launcherNote = new LinkLabel
            {
                AutoSize = false,
                Location = new Point(20, 520),
                Size = new Size(380, 52),
                ForeColor = Color.FromArgb(230, 200, 90),
                LinkColor = Color.FromArgb(120, 180, 240),
                ActiveLinkColor = Color.White,
                Font = new Font("Malgun Gothic", 8.5f),
                Visible = false,
            };
            launcherNote.LinkClicked += delegate { try { Process.Start(Updater.ReleasesPage); } catch { } };
            AcceptButton = play;
            CancelButton = quit;
            Controls.AddRange(new Control[] { title, sub, box, status, play, quit, versions, update, launcherNote });
            ResumeLayout(false);
            PerformLayout();
            FormClosing += delegate(object sender, FormClosingEventArgs e)
            {
                if (busy) { e.Cancel = true; status.Text = "업데이트하는 중에는 닫을 수 없습니다. 잠시 기다려 주세요."; }
            };
            Shown += delegate { LookForUpdate(); };
            UpdateStatus();
            ShowVersions();
        }

        bool UpdateAvailable
        {
            get
            {
                if (latest == null || !Updater.ModInstalled) return false;
                Version mod = Updater.InstalledVersion();
                return mod == null || latest > mod;
            }
        }

        // The version line, and the update button in its plain or its "there is a newer release" colours.
        void ShowVersions()
        {
            Version mod = Updater.InstalledVersion();
            versions.Text = "한글 모드 " + (mod != null ? mod.ToString() : Updater.ModInstalled ? "(판 알 수 없음)" : "없음") +
                "  ·  런처 " + Program.LauncherVersion.ToString(3);
            bool available = UpdateAvailable;
            update.BackColor = available ? Color.FromArgb(230, 200, 90) : BackColor;
            update.ForeColor = available ? Color.FromArgb(24, 27, 31) : ForeColor;
            update.Font = new Font("Malgun Gothic", 9f, available ? FontStyle.Bold : FontStyle.Regular);
            tip.SetToolTip(update, available ? "새 판(" + latest + ")이 있습니다. 누르면 받을지 물어봅니다." : "새 판이 있는지 확인합니다.");
            ShowLauncherNote();
        }

        // The line about a newer launcher at the bottom, with the window as tall as it takes; without one the
        // window ends below the update button as before. (All in the window's own, scaled measures.)
        void ShowLauncherNote()
        {
            Version newer = Updater.NewerLauncher(latestLauncher);
            if (newer != null)
            {
                const string link = "릴리스 페이지 열기";
                string text = Updater.LauncherNotice(newer) + " " + link;
                if (launcherNote.Text != text)
                {
                    launcherNote.Text = text;
                    launcherNote.Links.Clear();
                    launcherNote.Links.Add(text.Length - link.Length, link.Length);
                }
            }
            launcherNote.Visible = newer != null;
            int height = (newer != null ? launcherNote.Bottom : update.Bottom) + (update.Top - play.Bottom);
            if (ClientSize.Height != height) ClientSize = new Size(ClientSize.Width, height);
        }

        // Once, when the window opens: asks which release is the latest so that the button can show it.
        // Quiet: no message, and no network or a refusal from GitHub just leaves the button plain.
        async void LookForUpdate()
        {
            if (!Updater.ModInstalled) return;
            try
            {
                ReleaseInfo release = await Task.Run(() => Updater.Latest(8000));
                if (IsDisposed) return;
                latest = release.Version;
                latestLauncher = release.Launcher;
                ShowVersions();
                if (UpdateAvailable && !busy && status.Text == "")
                    status.Text = "새 판(" + latest + ")이 있습니다. [업데이트]를 누르면 받을 수 있습니다.";
            }
            catch { }
        }

        // [업데이트]: asks again, and downloads and installs if the user agrees.
        async void CheckForUpdate()
        {
            if (busy) return;
            if (!Updater.ModInstalled)
            {
                MessageBox.Show(this, "한국어 모드가 설치되어 있지 않습니다. 먼저 배포판의 install.cmd 로 설치하세요.\n" + Updater.ReleasesPage,
                    Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            busy = true;
            play.Enabled = update.Enabled = false;
            string zip = null;
            try
            {
                status.Text = "새 판이 있는지 확인하는 중...";
                ReleaseInfo release = await Task.Run(() => Updater.Latest());
                latest = release.Version;
                latestLauncher = release.Launcher;
                ShowLauncherNote();
                Version installed = Updater.InstalledVersion();
                if (installed != null && release.Version <= installed)
                {
                    status.Text = "최신 판입니다 (한글 모드 " + installed + ").";
                    return;
                }
                status.Text = "새 판이 있습니다: " + release.Version;
                if (MessageBox.Show(this,
                        "새 판이 있습니다.\n\n설치된 판: " + (installed != null ? installed.ToString() : "알 수 없음") +
                        "\n새 판: " + release.Version + " (" + (release.Size / 1048576.0).ToString("0.0") + " MB)\n\n" +
                        "한글 모드(번역표와 글꼴)를 내려받아 바꿉니다. 런처와 게임 파일은 바꾸지 않습니다.\n" +
                        (Updater.NewerLauncher(release.Launcher) == null ? "지금 업데이트할까요?" :
                            "\n" + Updater.LauncherNotice(Updater.NewerLauncher(release.Launcher)) +
                            "\n(그렇게 하면 한글 모드도 함께 새 판이 됩니다. 그러려면 [아니요]를 누르세요.)\n\n지금 한글 모드만 업데이트할까요?"),
                        Text, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
                {
                    status.Text = "업데이트하지 않았습니다 (새 판: " + release.Version + ").";
                    return;
                }
                if (Program.GameIsRunning()) throw new UpdateException("MechWarrior 5 가 실행 중입니다. 게임을 종료한 뒤 다시 시도하세요.");
                int shown = -1;
                zip = await Task.Run(() => Updater.Download(release, delegate(long done, long total)
                {
                    int percent = (int)(done * 100 / total);
                    if (percent == shown) return;
                    shown = percent;
                    try { BeginInvoke((MethodInvoker)delegate { status.Text = "내려받는 중... " + percent + "%"; }); } catch { }
                }));
                status.Text = "한글 모드를 바꾸는 중...";
                string path = zip;
                UpdateResult result = await Task.Run(() => Updater.Apply(path, release.Version));
                status.Text = "한글 모드를 " + result.Version + " 판으로 업데이트했습니다.";
                MessageBox.Show(this, "한글 모드를 " + result.Version + " 판으로 업데이트했습니다." + Updater.Notes(result),
                    Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            catch (UpdateException e)
            {
                status.Text = "업데이트하지 못했습니다.";
                MessageBox.Show(this, e.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
            catch (Exception e)
            {
                status.Text = "업데이트하지 못했습니다.";
                MessageBox.Show(this, e.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                if (zip != null) Updater.CleanUp(zip);
                busy = false;
                play.Enabled = update.Enabled = true;
                ShowVersions();
            }
        }

        string Selected
        {
            get
            {
                foreach (RadioButton r in radios) if (r.Checked) return (string)r.Tag;
                return Program.Korean;
            }
        }

        void UpdateStatus()
        {
            string text = "";
            if (Selected == Program.Korean && !File.Exists(Program.ModPak))
                text = "한국어 모드(MW5KR)가 설치되어 있지 않습니다 (install.ps1).";
            else if (Selected != Program.Korean)
                text = "한국어 모드를 끄고 게임의 원래 글꼴로 시작합니다.";
            status.Text = text;
        }

        void Play()
        {
            if (busy) return;
            if (Program.GameIsRunning())
            {
                MessageBox.Show(this, "MechWarrior 5 가 이미 실행 중입니다. 게임을 종료한 뒤 다시 시도하세요.",
                    Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            string error = Program.Apply(Selected);
            if (error != null)
            {
                if (MessageBox.Show(this, error + "\n\n그래도 게임을 시작할까요?", Text,
                        MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) return;
            }
            error = Program.StartGame();
            if (error != null)
            {
                MessageBox.Show(this, error, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
            Close();
        }
    }
}
