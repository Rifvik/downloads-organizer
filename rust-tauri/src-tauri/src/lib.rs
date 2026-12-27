pub mod config;
pub mod organizer;
pub mod startup;
pub mod watcher;

use config::{default_categories, load_config, save_config, AppConfig, CategoryRule};
use organizer::{
    clear_history, execute_organize, load_history, scan_preview, undo_session, OrganizeSession,
    ScanPreview, UndoResult,
};
use std::collections::HashSet;
use std::process::Command;
use std::sync::{Arc, Mutex};
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Emitter, Manager, State, WindowEvent};
use watcher::FolderWatcher;

pub struct AppState {
    pub config: Arc<Mutex<AppConfig>>,
    pub watcher: Mutex<Option<FolderWatcher>>,
}

#[derive(serde::Serialize, Clone)]
pub struct WatcherStatus {
    pub active: bool,
    pub path: Option<String>,
}

fn start_watcher_internal(app: &AppHandle, state: &AppState) -> Result<WatcherStatus, String> {
    let mut guard = state.watcher.lock().map_err(|_| "Watcher lock poisoned")?;
    if let Some(mut existing) = guard.take() {
        existing.stop();
    }

    let app_handle = app.clone();
    let cfg_arc = Arc::clone(&state.config);
    let w = FolderWatcher::start(cfg_arc, move |session| {
        let _ = app_handle.emit("watcher-organized", &session);
    })?;

    let status = WatcherStatus {
        active: true,
        path: Some(w.watched_path().to_string()),
    };
    *guard = Some(w);
    let _ = app.emit("watcher-status", &status);
    Ok(status)
}

fn stop_watcher_internal(app: &AppHandle, state: &AppState) -> Result<WatcherStatus, String> {
    let mut guard = state.watcher.lock().map_err(|_| "Watcher lock poisoned")?;
    if let Some(mut existing) = guard.take() {
        existing.stop();
    }
    let status = WatcherStatus {
        active: false,
        path: None,
    };
    let _ = app.emit("watcher-status", &status);
    Ok(status)
}

#[tauri::command]
fn get_config(state: State<'_, AppState>) -> Result<AppConfig, String> {
    let cfg = state.config.lock().map_err(|_| "Config lock poisoned")?;
    Ok(cfg.clone())
}

#[tauri::command]
fn get_default_categories() -> Vec<CategoryRule> {
    default_categories()
}

#[tauri::command]
fn update_config(
    app: AppHandle,
    state: State<'_, AppState>,
    new_config: AppConfig,
) -> Result<AppConfig, String> {
    let (prev_startup, prev_startup_mode, prev_watch, prev_folder) = {
        let cur = state.config.lock().map_err(|_| "Config lock poisoned")?;
        (
            cur.run_on_startup,
            cur.startup_mode.clone(),
            cur.auto_watch,
            cur.target_folder.clone(),
        )
    };

    // Update Windows startup registry if toggled or mode changed
    if new_config.run_on_startup != prev_startup
        || (new_config.run_on_startup && new_config.startup_mode != prev_startup_mode)
    {
        startup::set_startup_enabled(new_config.run_on_startup, &new_config.startup_mode)?;
    }

    save_config(&new_config)?;
    {
        let mut cur = state.config.lock().map_err(|_| "Config lock poisoned")?;
        *cur = new_config.clone();
    }

    // Restart or stop watcher if auto_watch or target folder changed
    if new_config.auto_watch && (!prev_watch || new_config.target_folder != prev_folder) {
        let _ = start_watcher_internal(&app, &state);
    } else if !new_config.auto_watch && prev_watch {
        let _ = stop_watcher_internal(&app, &state);
    }

    Ok(new_config)
}

#[tauri::command]
fn scan_target(state: State<'_, AppState>) -> Result<ScanPreview, String> {
    let cfg = state
        .config
        .lock()
        .map_err(|_| "Config lock poisoned")?
        .clone();
    scan_preview(&cfg)
}

#[tauri::command]
async fn run_organize(
    app: AppHandle,
    state: State<'_, AppState>,
    selected_paths: Option<Vec<String>>,
) -> Result<OrganizeSession, String> {
    let cfg = state
        .config
        .lock()
        .map_err(|_| "Config lock poisoned")?
        .clone();
    let allow_set: Option<HashSet<String>> = selected_paths.map(|v| v.into_iter().collect());

    tauri::async_runtime::spawn_blocking(move || {
        execute_organize(&cfg, allow_set.as_ref(), "manual", |prog| {
            let _ = app.emit("organize-progress", &prog);
        })
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command]
fn get_history() -> Vec<OrganizeSession> {
    load_history()
}

#[tauri::command]
fn undo_organize_session(session_id: String) -> Result<UndoResult, String> {
    undo_session(&session_id)
}

#[tauri::command]
fn wipe_history() -> Result<(), String> {
    clear_history()
}

#[tauri::command]
fn toggle_watcher(
    app: AppHandle,
    state: State<'_, AppState>,
    enable: bool,
) -> Result<WatcherStatus, String> {
    {
        let mut cfg = state.config.lock().map_err(|_| "Config lock poisoned")?;
        cfg.auto_watch = enable;
        save_config(&cfg)?;
    }
    if enable {
        start_watcher_internal(&app, &state)
    } else {
        stop_watcher_internal(&app, &state)
    }
}

#[tauri::command]
fn get_watcher_status(state: State<'_, AppState>) -> Result<WatcherStatus, String> {
    let guard = state.watcher.lock().map_err(|_| "Watcher lock poisoned")?;
    Ok(WatcherStatus {
        active: guard.is_some(),
        path: guard.as_ref().map(|w| w.watched_path().to_string()),
    })
}

#[tauri::command]
async fn pick_folder(current: Option<String>) -> Option<String> {
    tauri::async_runtime::spawn_blocking(move || {
        let mut dialog = rfd::FileDialog::new().set_title("Select Target Folder");
        if let Some(dir) = current {
            let p = std::path::PathBuf::from(dir);
            if p.exists() && p.is_dir() {
                dialog = dialog.set_directory(p);
            }
        }
        dialog.pick_folder().map(|p| p.to_string_lossy().to_string())
    })
    .await
    .ok()
    .flatten()
}

#[tauri::command]
fn open_in_explorer(path: String) -> Result<(), String> {
    let p = std::path::PathBuf::from(&path);
    if !p.exists() {
        return Err(format!("Path does not exist: {path}"));
    }

    #[cfg(windows)]
    {
        if p.is_file() {
            Command::new("explorer")
                .args(["/select,", &path])
                .spawn()
                .map_err(|e| e.to_string())?;
        } else {
            Command::new("explorer")
                .arg(&path)
                .spawn()
                .map_err(|e| e.to_string())?;
        }
    }

    #[cfg(not(windows))]
    {
        let _ = Command::new("xdg-open").arg(&path).spawn();
    }

    Ok(())
}

pub fn run() {
    let args: Vec<String> = std::env::args().collect();
    let cfg = load_config();

    // Headless one-shot silent mode (e.g. triggered on Windows startup in "silent" mode)
    if args.iter().any(|a| a == "--silent") {
        let _ = execute_organize(&cfg, None, "silent", |_| {});
        return;
    }

    let start_hidden = args.iter().any(|a| a == "--background");
    let auto_watch_on_boot = cfg.auto_watch || start_hidden;

    let app_state = AppState {
        config: Arc::new(Mutex::new(cfg)),
        watcher: Mutex::new(None),
    };

    tauri::Builder::default()
        .manage(app_state)
        .setup(move |app| {
            // Build native System Tray
            let show_i = MenuItem::with_id(app, "show", "Open Dashboard", true, None::<&str>)?;
            let organize_i = MenuItem::with_id(app, "organize", "Organize Now", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_i, &organize_i, &quit_i])?;

            let mut tray_builder = TrayIconBuilder::with_id("main-tray")
                .tooltip("Downloads Organizer")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "show" => {
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.show();
                            let _ = win.unminimize();
                            let _ = win.set_focus();
                        }
                    }
                    "organize" => {
                        let app_handle = app.clone();
                        let cfg_opt = app
                            .state::<AppState>()
                            .config
                            .lock()
                            .ok()
                            .map(|g| g.clone());
                        if let Some(cfg_clone) = cfg_opt {
                            std::thread::spawn(move || {
                                if let Ok(session) =
                                    execute_organize(&cfg_clone, None, "tray", |_| {})
                                {
                                    let _ = app_handle.emit("watcher-organized", &session);
                                }
                            });
                        }
                    }
                    "quit" => {
                        let state = app.state::<AppState>();
                        let _ = stop_watcher_internal(app, &state);
                        app.exit(0);
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        let app = tray.app_handle();
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.show();
                            let _ = win.unminimize();
                            let _ = win.set_focus();
                        }
                    }
                });

            if let Some(icon) = app.default_window_icon() {
                tray_builder = tray_builder.icon(icon.clone());
            }
            tray_builder.build(app)?;

            if start_hidden {
                if let Some(win) = app.get_webview_window("main") {
                    let _ = win.hide();
                }
            }

            if auto_watch_on_boot {
                let state = app.state::<AppState>();
                let _ = start_watcher_internal(app.handle(), &state);
            }

            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                let state = window.state::<AppState>();
                let should_hide = state
                    .config
                    .lock()
                    .map(|c| c.minimize_to_tray)
                    .unwrap_or(false);
                if should_hide {
                    api.prevent_close();
                    let _ = window.hide();
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_config,
            get_default_categories,
            update_config,
            scan_target,
            run_organize,
            get_history,
            undo_organize_session,
            wipe_history,
            toggle_watcher,
            get_watcher_status,
            pick_folder,
            open_in_explorer,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Downloads Organizer");
}
