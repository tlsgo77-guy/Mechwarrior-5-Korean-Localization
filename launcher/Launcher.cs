// MechWarrior 5: Mercenaries language-select launcher.
// The game keeps its language in GameUserSettings.ini (LanguageCulture=xx) and loads mods that
// are enabled in MW5Mercs\Mods\modlist.json. This launcher writes both and starts the game:
//   Korean          LanguageCulture=ko-KR, mod MW5KR enabled (Korean table + Hangul fonts)
//   other languages LanguageCulture=<id>,  mod MW5KR disabled (the game's own fonts)
// The game is started through Steam ("-applaunch 784080"), falling back to MechWarrior.exe.
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("MechWarrior 5 Korean Launcher")]
[assembly: AssemblyProduct("MechWarrior5-KR")]
[assembly: AssemblyVersion("1.0.0.0")]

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

        static string GameVersion()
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

    sealed class MainForm : Form
    {
        readonly RadioButton[] radios;
        readonly Label status;

        public MainForm()
        {
            Text = "MechWarrior 5 - 언어 선택";
            Font = new Font("Malgun Gothic", 10f);
            AutoScaleMode = AutoScaleMode.Dpi;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(420, 482);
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
            Button play = new Button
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
            AcceptButton = play;
            CancelButton = quit;
            Controls.AddRange(new Control[] { title, sub, box, status, play, quit });
            UpdateStatus();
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
