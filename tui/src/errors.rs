//! 持久化错误历史：JSONL 供 clash log --error 和 agent 读取。
//! 修改时间：2026-12-06 01:00:00 +08:00
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::Path,
    time::{SystemTime, UNIX_EPOCH},
};

pub fn append(path: &Path, operation: &str, error: &str) -> std::io::Result<()> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)?;
    }
    let mut options = OpenOptions::new();
    options.create(true).append(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(path)?;
    let entry = serde_json::json!({"timestamp": SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs(), "operation": operation, "error": error});
    writeln!(file, "{entry}")
}

#[cfg(test)]
mod tests {
    #[test]
    fn history_preserves_multiline_errors_as_json_records() {
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../shell/tests");
        let path = root.join(format!("errors-{}.jsonl", std::process::id()));
        super::append(&path, "select", "HTTP 400\nnode missing").unwrap();
        let text = std::fs::read_to_string(&path).unwrap();
        let row: serde_json::Value = serde_json::from_str(text.trim()).unwrap();
        assert_eq!(row["error"], "HTTP 400\nnode missing");
        std::fs::remove_file(path).unwrap();
    }
}
