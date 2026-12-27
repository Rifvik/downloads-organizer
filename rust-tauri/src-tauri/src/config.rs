use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CategoryRule {
    pub id: String,
    pub name: String,
    pub icon: String,
    pub color: String,
    pub extensions: Vec<String>,
    pub enabled: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct AppConfig {
    pub target_folder: String,
    pub move_folders: bool,
    pub skip_hidden: bool,
    pub auto_watch: bool,
    pub watch_debounce_ms: u64,
    pub minimize_to_tray: bool,
    pub run_on_startup: bool,
    pub startup_mode: String, // "tray" | "silent"
    pub theme: String,        // "system" | "light" | "dark"
    pub ignored_extensions: Vec<String>,
    pub ignored_names: Vec<String>,
    pub categories: Vec<CategoryRule>,
}

impl Default for AppConfig {
    fn default() -> Self {
        let default_downloads = dirs::download_dir()
            .or_else(|| dirs::home_dir().map(|h| h.join("Downloads")))
            .unwrap_or_else(|| PathBuf::from("."))
            .to_string_lossy()
            .to_string();

        Self {
            target_folder: default_downloads,
            move_folders: false,
            skip_hidden: true,
            auto_watch: false,
            watch_debounce_ms: 2500,
            minimize_to_tray: true,
            run_on_startup: false,
            startup_mode: "tray".to_string(),
            theme: "system".to_string(),
            ignored_extensions: vec![
                ".crdownload".into(),
                ".part".into(),
                ".tmp".into(),
                ".temp".into(),
                ".opdownload".into(),
                ".download".into(),
                ".aria2".into(),
                ".!ut".into(),
                ".lnk".into(),
            ],
            ignored_names: vec![
                "desktop.ini".into(),
                "thumbs.db".into(),
                ".ds_store".into(),
            ],
            categories: default_categories(),
        }
    }
}

pub fn default_categories() -> Vec<CategoryRule> {
    vec![
        CategoryRule {
            id: "apps".into(),
            name: "Apps & Installers".into(),
            icon: "package".into(),
            color: "#3B82F6".into(),
            extensions: vec![
                ".exe", ".msi", ".msix", ".bat", ".cmd", ".ps1", ".apk", ".appx", ".dmg",
            ]
            .into_iter()
            .map(String::from)
            .collect(),
            enabled: true,
        },
        CategoryRule {
            id: "images".into(),
            name: "Images".into(),
            icon: "image".into(),
            color: "#10B981".into(),
            extensions: vec![
                ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".bmp", ".tiff",
                ".tif", ".avif", ".heic", ".psd", ".ai", ".raw",
            ]
            .into_iter()
            .map(String::from)
            .collect(),
            enabled: true,
        },
        CategoryRule {
            id: "media".into(),
            name: "Videos & Media".into(),
            icon: "film".into(),
            color: "#8B5CF6".into(),
            extensions: vec![
                ".mp4", ".mkv", ".mov", ".avi", ".wmv", ".flv", ".webm", ".m4v", ".mp3",
                ".wav", ".flac", ".aac", ".m4a", ".ogg", ".opus",
            ]
            .into_iter()
            .map(String::from)
            .collect(),
            enabled: true,
        },
        CategoryRule {
            id: "documents".into(),
            name: "Documents".into(),
            icon: "file-text".into(),
            color: "#F59E0B".into(),
            extensions: vec![
                ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".csv",
                ".md", ".epub", ".rtf", ".odt", ".ods", ".json", ".xml", ".yaml", ".yml",
            ]
            .into_iter()
            .map(String::from)
            .collect(),
            enabled: true,
        },
        CategoryRule {
            id: "archives".into(),
            name: "Zips & Archives".into(),
            icon: "archive".into(),
            color: "#EC4899".into(),
            extensions: vec![
                ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".zst", ".iso", ".tgz",
                ".tar.gz", ".tar.bz2", ".tar.xz",
            ]
            .into_iter()
            .map(String::from)
            .collect(),
            enabled: true,
        },
        CategoryRule {
            id: "code".into(),
            name: "Code & Scripts".into(),
            icon: "code".into(),
            color: "#06B6D4".into(),
            extensions: vec![
                ".py", ".rs", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".sql", ".sh",
                ".c", ".cpp", ".h", ".go", ".java", ".cs", ".toml",
            ]
            .into_iter()
            .map(String::from)
            .collect(),
            enabled: true,
        },
    ]
}

pub fn app_data_dir() -> PathBuf {
    let base = dirs::config_dir()
        .or_else(dirs::home_dir)
        .unwrap_or_else(|| PathBuf::from("."));
    let dir = base.join("DownloadsOrganizer");
    let _ = fs::create_dir_all(&dir);
    dir
}

pub fn config_path() -> PathBuf {
    app_data_dir().join("config.json")
}

pub fn history_path() -> PathBuf {
    app_data_dir().join("history.json")
}

pub fn load_config() -> AppConfig {
    let path = config_path();
    let mut cfg = match fs::read_to_string(&path) {
        Ok(content) => serde_json::from_str::<AppConfig>(&content).unwrap_or_default(),
        Err(_) => AppConfig::default(),
    };
    // Sync startup checkbox with real Windows registry state
    cfg.run_on_startup = crate::startup::is_startup_enabled();
    cfg
}

pub fn save_config(cfg: &AppConfig) -> Result<(), String> {
    let path = config_path();
    let tmp = path.with_extension("json.tmp");
    let json = serde_json::to_string_pretty(cfg).map_err(|e| e.to_string())?;
    fs::write(&tmp, json).map_err(|e| format!("Failed to write config: {e}"))?;
    fs::rename(&tmp, &path).map_err(|e| format!("Failed to commit config: {e}"))?;
    Ok(())
}
