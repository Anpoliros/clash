//! mihomo 进程状态：只基于工作目录中的 mihomo.pid 识别后端状态。

//! 修改时间：2026-12-05 22:45:00 +08:00

use std::{fs, path::PathBuf};

#[derive(Clone)]
pub struct MihomoProcess {
    work_dir: PathBuf,
}

impl MihomoProcess {
    pub fn new(work_dir: PathBuf) -> Self {
        Self { work_dir }
    }

    // #----状态查询----
    pub fn pid(&self) -> Option<u32> {
        let pid_path = self.work_dir.join("mihomo.pid");
        fs::read_to_string(pid_path).ok()?.trim().parse().ok()
    }

    pub fn is_running(&self) -> bool {
        self.pid()
            .filter(|pid| *pid > 0 && *pid <= i32::MAX as u32)
            .map(|pid| {
                // 信号 0 只检查进程；EPERM 表示进程存在但属于其他用户。
                let result = unsafe { libc::kill(pid as libc::pid_t, 0) };
                result == 0 || std::io::Error::last_os_error().raw_os_error() == Some(libc::EPERM)
            })
            .unwrap_or(false)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_process_state_without_proc_filesystem() {
        let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../shell/tests")
            .join(format!(".macos-process-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let process = MihomoProcess::new(dir.clone());
        let pid_file = dir.join("mihomo.pid");
        assert!(!process.is_running());
        fs::write(&pid_file, std::process::id().to_string()).unwrap();
        assert!(process.is_running());
        for invalid in ["0", "4294967295", "invalid"] {
            fs::write(&pid_file, invalid).unwrap();
            assert!(!process.is_running());
        }
        fs::remove_dir_all(dir).unwrap();
    }
}
