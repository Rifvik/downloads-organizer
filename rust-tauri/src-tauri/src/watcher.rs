use crate::config::AppConfig;
use crate::organizer::{execute_organize, OrganizeSession};
use notify::{Config as NotifyConfig, Event, RecommendedWatcher, RecursiveMode, Watcher};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

pub struct FolderWatcher {
    stop_flag: Arc<AtomicBool>,
    handle: Option<std::thread::JoinHandle<()>>,
    watched_path: String,
}

impl FolderWatcher {
    pub fn start<F>(cfg_arc: Arc<Mutex<AppConfig>>, on_session: F) -> Result<Self, String>
    where
        F: Fn(OrganizeSession) + Send + 'static,
    {
        let (target_path, debounce_ms) = {
            let cfg = cfg_arc.lock().map_err(|_| "Config lock poisoned")?;
            (cfg.target_folder.clone(), cfg.watch_debounce_ms.max(500))
        };

        let path = PathBuf::from(&target_path);
        crate::organizer::validate_target_folder(&path)?;

        let stop_flag = Arc::new(AtomicBool::new(false));
        let stop_clone = Arc::clone(&stop_flag);
        let watched_path = target_path.clone();

        let (tx, rx) = std::sync::mpsc::channel::<notify::Result<Event>>();
        let mut watcher = RecommendedWatcher::new(
            move |res| {
                let _ = tx.send(res);
            },
            NotifyConfig::default(),
        )
        .map_err(|e| format!("Failed to create filesystem watcher: {e}"))?;

        watcher
            .watch(&path, RecursiveMode::NonRecursive)
            .map_err(|e| format!("Failed to watch {}: {e}", path.display()))?;

        let handle = std::thread::spawn(move || {
            let _keep_alive = watcher;
            let mut dirty_since: Option<Instant> = None;
            let debounce = Duration::from_millis(debounce_ms);

            while !stop_clone.load(Ordering::Relaxed) {
                match rx.recv_timeout(Duration::from_millis(250)) {
                    Ok(Ok(event)) => {
                        use notify::EventKind;
                        match event.kind {
                            EventKind::Create(_) | EventKind::Modify(_) => {
                                dirty_since = Some(Instant::now());
                            }
                            _ => {}
                        }
                    }
                    Ok(Err(_)) => {}
                    Err(std::sync::mpsc::RecvTimeoutError::Timeout) => {}
                    Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => break,
                }

                if let Some(ts) = dirty_since {
                    if ts.elapsed() >= debounce {
                        dirty_since = None;
                        let cfg_snapshot = match cfg_arc.lock() {
                            Ok(g) => g.clone(),
                            Err(_) => continue,
                        };
                        if let Ok(session) =
                            execute_organize(&cfg_snapshot, None, "watcher", |_| {})
                        {
                            if !session.records.is_empty() {
                                on_session(session);
                            }
                        }
                    }
                }
            }
        });

        Ok(Self {
            stop_flag,
            handle: Some(handle),
            watched_path,
        })
    }

    pub fn watched_path(&self) -> &str {
        &self.watched_path
    }

    pub fn stop(&mut self) {
        self.stop_flag.store(true, Ordering::Relaxed);
        if let Some(h) = self.handle.take() {
            let _ = h.join();
        }
    }
}

impl Drop for FolderWatcher {
    fn drop(&mut self) {
        self.stop();
    }
}
