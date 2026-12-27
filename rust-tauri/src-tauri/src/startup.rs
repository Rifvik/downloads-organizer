#[cfg(windows)]
const STARTUP_KEY: &str = r"Software\Microsoft\Windows\CurrentVersion\Run";
#[cfg(windows)]
const APP_REG_NAME: &str = "DownloadsOrganizer";

/// Returns whether the app is currently registered in HKCU\...\Run.
pub fn is_startup_enabled() -> bool {
    #[cfg(windows)]
    {
        use winreg::enums::HKEY_CURRENT_USER;
        use winreg::RegKey;

        let hkcu = RegKey::predef(HKEY_CURRENT_USER);
        if let Ok(key) = hkcu.open_subkey(STARTUP_KEY) {
            return key.get_value::<String, _>(APP_REG_NAME).is_ok();
        }
        false
    }
    #[cfg(not(windows))]
    {
        false
    }
}

/// Enable or disable Windows startup entry with properly quoted executable path.
/// `mode` can be `"tray"` (`--background`) or `"silent"` (`--silent`).
pub fn set_startup_enabled(enable: bool, mode: &str) -> Result<(), String> {
    #[cfg(windows)]
    {
        use winreg::enums::{HKEY_CURRENT_USER, KEY_SET_VALUE};
        use winreg::RegKey;

        let hkcu = RegKey::predef(HKEY_CURRENT_USER);
        let key = hkcu
            .open_subkey_with_flags(STARTUP_KEY, KEY_SET_VALUE)
            .map_err(|e| format!("Failed to open Windows startup registry key: {e}"))?;

        if enable {
            let exe = std::env::current_exe()
                .map_err(|e| format!("Could not resolve executable path: {e}"))?;
            let flag = if mode == "silent" {
                "--silent"
            } else {
                "--background"
            };
            let cmd = format!("\"{}\" {}", exe.display(), flag);
            key.set_value(APP_REG_NAME, &cmd)
                .map_err(|e| format!("Failed to register startup command: {e}"))?;
        } else {
            match key.delete_value(APP_REG_NAME) {
                Ok(()) => {}
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                Err(e) => return Err(format!("Failed to remove startup entry: {e}")),
            }
        }
        Ok(())
    }
    #[cfg(not(windows))]
    {
        let _ = (enable, mode);
        Ok(())
    }
}
