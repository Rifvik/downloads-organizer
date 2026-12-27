use crate::config::{history_path, AppConfig};
use chrono::Utc;
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use uuid::Uuid;

const COMPOUND_EXTENSIONS: &[&str] = &[
    ".tar.gz",
    ".tar.bz2",
    ".tar.xz",
    ".tar.zst",
    ".tar.lz4",
    ".d.ts",
];

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PlannedItem {
    pub name: String,
    pub source_path: String,
    pub dest_folder: String,
    pub category: String,
    pub category_color: String,
    pub size_bytes: u64,
    pub is_dir: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CategorySummary {
    pub name: String,
    pub icon: String,
    pub color: String,
    pub count: usize,
    pub total_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SkippedEntry {
    pub name: String,
    pub reason: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ScanPreview {
    pub target_folder: String,
    pub items: Vec<PlannedItem>,
    pub skipped: Vec<SkippedEntry>,
    pub categories: Vec<CategorySummary>,
    pub total_bytes: u64,
    pub warning: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MoveRecord {
    pub name: String,
    pub from: String,
    pub to: String,
    pub category: String,
    pub size_bytes: u64,
    pub is_dir: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OrganizeSession {
    pub id: String,
    pub timestamp: String,
    pub target_folder: String,
    pub trigger: String, // "manual" | "watcher" | "silent"
    pub records: Vec<MoveRecord>,
    pub skipped: Vec<SkippedEntry>,
    pub undone: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OrganizeProgress {
    pub current: usize,
    pub total: usize,
    pub current_item: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UndoResult {
    pub session_id: String,
    pub restored: usize,
    pub failed: Vec<String>,
}

/// Validates that a folder exists, is a directory, and is NOT a dangerous system/root directory.
pub fn validate_target_folder(target: &Path) -> Result<(), String> {
    if !target.exists() {
        return Err(format!("Folder does not exist: {}", target.display()));
    }
    if !target.is_dir() {
        return Err(format!("Path is not a directory: {}", target.display()));
    }

    let canon = target
        .canonicalize()
        .unwrap_or_else(|_| target.to_path_buf());
    let norm = normalize_cmp_path(&canon);

    // Block filesystem root (e.g. C:\ or /)
    if canon.parent().is_none() {
        return Err("Refusing to organize a filesystem root directory.".to_string());
    }

    // Block user home root (e.g. C:\Users\Name)
    if let Some(home) = dirs::home_dir() {
        let home_canon = home.canonicalize().unwrap_or(home);
        if norm == normalize_cmp_path(&home_canon) {
            return Err(
                "Refusing to organize your Home directory directly. Select a subfolder like Downloads."
                    .to_string(),
            );
        }
    }

    // Block critical Windows system roots
    #[cfg(windows)]
    {
        for env_key in ["SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"] {
            if let Ok(val) = std::env::var(env_key) {
                let sys_path = PathBuf::from(&val);
                let sys_canon = sys_path.canonicalize().unwrap_or(sys_path);
                let sys_norm = normalize_cmp_path(&sys_canon);
                if norm == sys_norm || norm.starts_with(&format!("{sys_norm}\\")) {
                    return Err(format!(
                        "Refusing to organize protected system directory: {}",
                        target.display()
                    ));
                }
            }
        }
    }

    Ok(())
}

fn normalize_cmp_path(p: &Path) -> String {
    let s = p.to_string_lossy().to_string();
    let trimmed = s.strip_prefix(r"\\?\").unwrap_or(&s);
    let trimmed = trimmed.trim_end_matches(['\\', '/']);
    #[cfg(windows)]
    {
        trimmed.to_lowercase()
    }
    #[cfg(not(windows))]
    {
        trimmed.to_string()
    }
}

/// Extracts compound or single lowercased extension (e.g. ".tar.gz", ".pdf").
pub fn extract_extension(filename: &str) -> String {
    let lower = filename.to_lowercase();
    for compound in COMPOUND_EXTENSIONS {
        if lower.ends_with(compound) && lower.len() > compound.len() {
            return (*compound).to_string();
        }
    }
    Path::new(&lower)
        .extension()
        .map(|e| format!(".{}", e.to_string_lossy()))
        .unwrap_or_default()
}

/// Splits filename into (stem, extension) while respecting compound extensions like `.tar.gz`.
pub fn split_stem_and_ext(filename: &str) -> (String, String) {
    let lower = filename.to_lowercase();
    for compound in COMPOUND_EXTENSIONS {
        if lower.ends_with(compound) && filename.len() > compound.len() {
            let cut = filename.len() - compound.len();
            return (filename[..cut].to_string(), filename[cut..].to_string());
        }
    }
    let path = Path::new(filename);
    match (path.file_stem(), path.extension()) {
        (Some(stem), Some(ext)) => (
            stem.to_string_lossy().to_string(),
            format!(".{}", ext.to_string_lossy()),
        ),
        _ => (filename.to_string(), String::new()),
    }
}

/// Computes a non-colliding destination path inside `dest_dir`.
pub fn safe_destination(dest_dir: &Path, filename: &str, is_dir: bool) -> PathBuf {
    let candidate = dest_dir.join(filename);
    if !candidate.exists() {
        return candidate;
    }

    let (stem, ext) = if is_dir {
        (filename.to_string(), String::new())
    } else {
        split_stem_and_ext(filename)
    };

    let mut counter = 1u32;
    loop {
        let next_name = format!("{stem}_({counter}){ext}");
        let next = dest_dir.join(next_name);
        if !next.exists() {
            return next;
        }
        counter += 1;
    }
}

fn is_hidden_entry(path: &Path, name: &str) -> bool {
    if name.starts_with('.') {
        return true;
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if let Ok(meta) = fs::symlink_metadata(path) {
            const FILE_ATTRIBUTE_HIDDEN: u32 = 0x2;
            const FILE_ATTRIBUTE_SYSTEM: u32 = 0x4;
            let attrs = meta.file_attributes();
            if (attrs & FILE_ATTRIBUTE_HIDDEN) != 0 || (attrs & FILE_ATTRIBUTE_SYSTEM) != 0 {
                return true;
            }
        }
    }
    let _ = path;
    false
}

/// Checks if a file is currently exclusively locked by another process on Windows.
fn is_file_in_use(path: &Path) -> bool {
    // Opening with write=true (without truncating) fails on Windows if another process holds a write lock.
    match fs::OpenOptions::new().read(true).write(true).open(path) {
        Ok(_) => false,
        Err(e) if e.kind() == std::io::ErrorKind::PermissionDenied => true,
        Err(e) => {
            // OS error 32 = ERROR_SHARING_VIOLATION, 33 = ERROR_LOCK_VIOLATION
            matches!(e.raw_os_error(), Some(32) | Some(33))
        }
    }
}

fn match_category(filename: &str, cfg: &AppConfig) -> (String, String, String) {
    let ext = extract_extension(filename);
    if !ext.is_empty() {
        for rule in &cfg.categories {
            if !rule.enabled {
                continue;
            }
            if rule
                .extensions
                .iter()
                .any(|e| e.eq_ignore_ascii_case(&ext))
            {
                return (rule.name.clone(), rule.icon.clone(), rule.color.clone());
            }
        }
    }
    ("Other".to_string(), "paperclip".to_string(), "#64748B".to_string())
}

fn protected_folder_names(cfg: &AppConfig) -> HashSet<String> {
    let mut set: HashSet<String> = cfg
        .categories
        .iter()
        .map(|c| c.name.to_lowercase())
        .collect();
    set.insert("folders".to_string());
    set.insert("other".to_string());
    set
}

fn current_exe_canon() -> Option<String> {
    std::env::current_exe()
        .ok()
        .map(|p| normalize_cmp_path(&p.canonicalize().unwrap_or(p)))
}

/// Scans `target_folder` without modifying disk and returns a complete Dry-Run preview.
pub fn scan_preview(cfg: &AppConfig) -> Result<ScanPreview, String> {
    let target = PathBuf::from(cfg.target_folder.trim());
    validate_target_folder(&target)?;

    let protected = protected_folder_names(cfg);
    let ignored_exts: HashSet<String> = cfg
        .ignored_extensions
        .iter()
        .map(|e| e.trim().to_lowercase())
        .filter(|e| !e.is_empty())
        .collect();
    let ignored_names: HashSet<String> = cfg
        .ignored_names
        .iter()
        .map(|n| n.trim().to_lowercase())
        .filter(|n| !n.is_empty())
        .collect();
    let self_exe = current_exe_canon();

    let entries = fs::read_dir(&target)
        .map_err(|e| format!("Could not read directory {}: {e}", target.display()))?;

    let mut items = Vec::new();
    let mut skipped = Vec::new();
    let mut summary_map: HashMap<String, CategorySummary> = HashMap::new();
    let mut total_bytes = 0u64;

    // Seed summary map with all enabled categories + Other (+ Folders if enabled)
    for rule in &cfg.categories {
        if rule.enabled {
            summary_map.insert(
                rule.name.clone(),
                CategorySummary {
                    name: rule.name.clone(),
                    icon: rule.icon.clone(),
                    color: rule.color.clone(),
                    count: 0,
                    total_bytes: 0,
                },
            );
        }
    }
    if cfg.move_folders {
        summary_map.insert(
            "Folders".to_string(),
            CategorySummary {
                name: "Folders".to_string(),
                icon: "folder".to_string(),
                color: "#F97316".to_string(),
                count: 0,
                total_bytes: 0,
            },
        );
    }
    summary_map.insert(
        "Other".to_string(),
        CategorySummary {
            name: "Other".to_string(),
            icon: "paperclip".to_string(),
            color: "#64748B".to_string(),
            count: 0,
            total_bytes: 0,
        },
    );

    for entry_res in entries {
        let entry = match entry_res {
            Ok(e) => e,
            Err(_) => continue,
        };
        let path = entry.path();
        let name = entry.file_name().to_string_lossy().to_string();
        let name_lower = name.to_lowercase();

        // Skip category output folders
        if protected.contains(&name_lower) {
            continue;
        }

        // Protect own executable
        if let Some(ref exe) = self_exe {
            let item_norm = normalize_cmp_path(&path.canonicalize().unwrap_or_else(|_| path.clone()));
            if &item_norm == exe {
                continue;
            }
        }

        // Skip symlinks/junctions safely
        let sym_meta = match fs::symlink_metadata(&path) {
            Ok(m) => m,
            Err(_) => continue,
        };
        if sym_meta.file_type().is_symlink() {
            skipped.push(SkippedEntry {
                name,
                reason: "Symlink skipped for safety".into(),
            });
            continue;
        }

        if ignored_names.contains(&name_lower) {
            continue;
        }

        if cfg.skip_hidden && is_hidden_entry(&path, &name) {
            continue;
        }

        if sym_meta.is_dir() {
            if !cfg.move_folders {
                continue;
            }
            let cat = "Folders".to_string();
            let color = "#F97316".to_string();
            items.push(PlannedItem {
                name,
                source_path: path.to_string_lossy().to_string(),
                dest_folder: target.join(&cat).to_string_lossy().to_string(),
                category: cat.clone(),
                category_color: color,
                size_bytes: 0,
                is_dir: true,
            });
            if let Some(s) = summary_map.get_mut(&cat) {
                s.count += 1;
            }
            continue;
        }

        // File handling
        let ext = extract_extension(&name);
        if !ext.is_empty() && ignored_exts.contains(&ext) {
            skipped.push(SkippedEntry {
                name,
                reason: format!("Ignored / active download ({ext})"),
            });
            continue;
        }

        let size = sym_meta.len();
        let (cat, icon, color) = match_category(&name, cfg);

        items.push(PlannedItem {
            name,
            source_path: path.to_string_lossy().to_string(),
            dest_folder: target.join(&cat).to_string_lossy().to_string(),
            category: cat.clone(),
            category_color: color.clone(),
            size_bytes: size,
            is_dir: false,
        });

        total_bytes += size;
        let entry_sum = summary_map.entry(cat.clone()).or_insert(CategorySummary {
            name: cat,
            icon,
            color,
            count: 0,
            total_bytes: 0,
        });
        entry_sum.count += 1;
        entry_sum.total_bytes += size;
    }

    items.sort_by(|a, b| a.category.cmp(&b.category).then(a.name.to_lowercase().cmp(&b.name.to_lowercase())));

    // Preserve configured category order in summaries
    let mut categories = Vec::new();
    for rule in &cfg.categories {
        if let Some(sum) = summary_map.remove(&rule.name) {
            categories.push(sum);
        }
    }
    if let Some(sum) = summary_map.remove("Folders") {
        categories.push(sum);
    }
    if let Some(sum) = summary_map.remove("Other") {
        categories.push(sum);
    }
    for (_, sum) in summary_map {
        categories.push(sum);
    }

    Ok(ScanPreview {
        target_folder: target.to_string_lossy().to_string(),
        items,
        skipped,
        categories,
        total_bytes,
        warning: None,
    })
}

fn move_path(src: &Path, dst: &Path) -> Result<(), String> {
    match fs::rename(src, dst) {
        Ok(()) => Ok(()),
        Err(rename_err) => {
            // Fallback for cross-device moves (files only)
            if src.is_file() {
                fs::copy(src, dst).map_err(|e| format!("Copy failed ({rename_err}): {e}"))?;
                fs::remove_file(src).map_err(|e| {
                    let _ = fs::remove_file(dst);
                    format!("Remove source failed: {e}")
                })?;
                Ok(())
            } else {
                Err(rename_err.to_string())
            }
        }
    }
}

/// Executes organization for either all scanned items or an optional allow-list of source paths.
pub fn execute_organize<F>(
    cfg: &AppConfig,
    selected_sources: Option<&HashSet<String>>,
    trigger: &str,
    mut on_progress: F,
) -> Result<OrganizeSession, String>
where
    F: FnMut(OrganizeProgress),
{
    let preview = scan_preview(cfg)?;
    let target = PathBuf::from(&preview.target_folder);

    let to_process: Vec<PlannedItem> = match selected_sources {
        Some(allowed) => preview
            .items
            .into_iter()
            .filter(|i| allowed.contains(&i.source_path))
            .collect(),
        None => preview.items,
    };

    let total = to_process.len();
    let mut records = Vec::new();
    let mut skipped = preview.skipped;

    for (idx, item) in to_process.into_iter().enumerate() {
        on_progress(OrganizeProgress {
            current: idx + 1,
            total,
            current_item: item.name.clone(),
        });

        let src = PathBuf::from(&item.source_path);
        if !src.exists() {
            continue;
        }

        if !item.is_dir && is_file_in_use(&src) {
            skipped.push(SkippedEntry {
                name: item.name,
                reason: "File is currently in use".into(),
            });
            continue;
        }

        let dest_dir = target.join(&item.category);
        if let Err(e) = fs::create_dir_all(&dest_dir) {
            skipped.push(SkippedEntry {
                name: item.name,
                reason: format!("Cannot create folder: {e}"),
            });
            continue;
        }

        let dst = safe_destination(&dest_dir, &item.name, item.is_dir);
        match move_path(&src, &dst) {
            Ok(()) => {
                records.push(MoveRecord {
                    name: item.name,
                    from: src.to_string_lossy().to_string(),
                    to: dst.to_string_lossy().to_string(),
                    category: item.category,
                    size_bytes: item.size_bytes,
                    is_dir: item.is_dir,
                });
            }
            Err(e) => {
                skipped.push(SkippedEntry {
                    name: item.name,
                    reason: format!("Move failed: {e}"),
                });
            }
        }
    }

    let session = OrganizeSession {
        id: Uuid::new_v4().to_string(),
        timestamp: Utc::now().to_rfc3339(),
        target_folder: preview.target_folder,
        trigger: trigger.to_string(),
        records,
        skipped,
        undone: false,
    };

    if !session.records.is_empty() {
        let _ = append_history(&session);
    }

    Ok(session)
}

pub fn load_history() -> Vec<OrganizeSession> {
    let path = history_path();
    match fs::read_to_string(&path) {
        Ok(content) => serde_json::from_str::<Vec<OrganizeSession>>(&content).unwrap_or_default(),
        Err(_) => Vec::new(),
    }
}

pub fn save_history(sessions: &[OrganizeSession]) -> Result<(), String> {
    let path = history_path();
    let tmp = path.with_extension("json.tmp");
    let json = serde_json::to_string_pretty(sessions).map_err(|e| e.to_string())?;
    fs::write(&tmp, json).map_err(|e| e.to_string())?;
    fs::rename(&tmp, &path).map_err(|e| e.to_string())?;
    Ok(())
}

pub fn append_history(session: &OrganizeSession) -> Result<(), String> {
    let mut history = load_history();
    history.insert(0, session.clone());
    history.truncate(50); // Keep last 50 sessions
    save_history(&history)
}

pub fn clear_history() -> Result<(), String> {
    save_history(&[])
}

/// Undoes a previously recorded organize session by moving each item back to its original path.
pub fn undo_session(session_id: &str) -> Result<UndoResult, String> {
    let mut history = load_history();
    let pos = history
        .iter()
        .position(|s| s.id == session_id)
        .ok_or_else(|| "Session not found in history.".to_string())?;

    if history[pos].undone {
        return Err("This session has already been undone.".to_string());
    }

    let result = undo_records(&history[pos].id, &history[pos].records);
    if result.restored > 0 || result.failed.is_empty() {
        history[pos].undone = true;
        save_history(&history)?;
    }

    Ok(result)
}

pub fn undo_records(session_id: &str, records: &[MoveRecord]) -> UndoResult {
    let mut restored = 0usize;
    let mut failed = Vec::new();
    let mut touched_dirs = HashSet::new();

    for rec in records.iter().rev() {
        let current = PathBuf::from(&rec.to);
        let original = PathBuf::from(&rec.from);

        if !current.exists() {
            failed.push(format!("Missing: {}", rec.name));
            continue;
        }

        if let Some(parent) = current.parent() {
            touched_dirs.insert(parent.to_path_buf());
        }

        let target_parent = match original.parent() {
            Some(p) => p,
            None => {
                failed.push(format!("Invalid original path: {}", rec.name));
                continue;
            }
        };

        let restore_dst = if original.exists() {
            safe_destination(target_parent, &rec.name, rec.is_dir)
        } else {
            original
        };

        match move_path(&current, &restore_dst) {
            Ok(()) => restored += 1,
            Err(e) => failed.push(format!("{}: {e}", rec.name)),
        }
    }

    // Remove empty category directories left behind
    for dir in touched_dirs {
        if let Ok(mut it) = fs::read_dir(&dir) {
            if it.next().is_none() {
                let _ = fs::remove_dir(&dir);
            }
        }
    }

    UndoResult {
        session_id: session_id.to_string(),
        restored,
        failed,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn compound_extension_conflict_naming() {
        let dir = tempdir().unwrap();
        let first = dir.path().join("archive.tar.gz");
        fs::write(&first, b"a").unwrap();

        let next = safe_destination(dir.path(), "archive.tar.gz", false);
        assert_eq!(next.file_name().unwrap(), "archive_(1).tar.gz");
    }

    #[test]
    fn blocks_root_and_non_dir() {
        let dir = tempdir().unwrap();
        let file = dir.path().join("not_a_dir.txt");
        fs::write(&file, b"hi").unwrap();
        assert!(validate_target_folder(&file).is_err());

        #[cfg(windows)]
        {
            assert!(validate_target_folder(Path::new(r"C:\")).is_err());
            assert!(validate_target_folder(Path::new(r"C:\Windows")).is_err());
        }
    }

    #[test]
    fn skips_partial_downloads_and_roundtrips_undo() {
        let dir = tempdir().unwrap();
        let root = dir.path();

        fs::write(root.join("report.pdf"), b"pdf-data").unwrap();
        fs::write(root.join("photo.png"), b"png-data").unwrap();
        fs::write(root.join("movie.crdownload"), b"partial").unwrap();
        fs::write(root.join("desktop.ini"), b"sys").unwrap();
        fs::write(root.join("archive.tar.gz"), b"tar").unwrap();

        let mut cfg = AppConfig::default();
        cfg.target_folder = root.to_string_lossy().to_string();

        let preview = scan_preview(&cfg).unwrap();
        assert_eq!(preview.items.len(), 3);
        assert_eq!(preview.skipped.len(), 1);
        assert!(preview.skipped[0].name == "movie.crdownload");

        // Organize
        let mut progress_hits = 0usize;
        let session = execute_organize(&cfg, None, "test", |_| progress_hits += 1).unwrap();
        assert_eq!(progress_hits, 3);
        assert_eq!(session.records.len(), 3);
        assert!(root.join("Documents").join("report.pdf").exists());
        assert!(root.join("Images").join("photo.png").exists());
        assert!(root.join("Zips & Archives").join("archive.tar.gz").exists());
        assert!(root.join("movie.crdownload").exists()); // untouched!

        // Undo
        let undo = undo_records(&session.id, &session.records);
        assert_eq!(undo.restored, 3);
        assert!(undo.failed.is_empty());
        assert!(root.join("report.pdf").exists());
        assert!(root.join("photo.png").exists());
        assert!(root.join("archive.tar.gz").exists());
        // Empty category dirs should be cleaned up
        assert!(!root.join("Documents").exists());
    }
}
