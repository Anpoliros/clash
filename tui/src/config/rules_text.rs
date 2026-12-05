//! .rules 文本解析和内核翻译；priority 越大越优先，0 最低。
//! 修改时间：2026-12-06 02:00:00 +08:00
use anyhow::{bail, Context, Result};
use std::{fs, path::Path};

pub fn compile(line: &str, proxy: &str) -> Result<String> {
    let parts: Vec<_> = line
        .split(|c: char| c == ',' || c.is_whitespace())
        .filter(|s| !s.is_empty())
        .collect();
    if !(3..=4).contains(&parts.len()) {
        bail!("规则应为 地址 类型 DIRECT/PROXY [no-resolve]");
    }
    let kind = parts[1].replace('_', "-");
    if ![
        "DOMAIN",
        "DOMAIN-SUFFIX",
        "DOMAIN-KEYWORD",
        "IP-CIDR",
        "IP-CIDR6",
        "GEOIP",
        "DST-PORT",
        "SRC-IP-CIDR",
    ]
    .contains(&kind.as_str())
    {
        bail!("不支持的规则类型：{}", parts[1]);
    }
    let target = match parts[2] {
        "DIRECT" => "DIRECT",
        "PROXY" => proxy,
        _ => bail!("仅支持 DIRECT/PROXY"),
    };
    let mut result = format!("{kind},{},{target}", parts[0]);
    if parts.len() == 4 {
        if parts[3] != "no-resolve" || !["IP-CIDR", "IP-CIDR6", "GEOIP"].contains(&kind.as_str()) {
            bail!("无效规则选项");
        }
        result.push_str(",no-resolve");
    }
    Ok(result)
}

pub fn read(path: &Path) -> Result<(u32, bool, Vec<String>)> {
    let text = fs::read_to_string(path)?;
    let mut priority = None;
    let mut enabled = true;
    let mut rules = Vec::new();
    for (index, line) in text.lines().enumerate() {
        let line = line.trim();
        if let Some(value) = line
            .strip_prefix("# priority:")
            .or_else(|| line.strip_prefix("priority:"))
        {
            if priority.is_some() {
                bail!("{}:{} 重复 priority", path.display(), index + 1);
            }
            priority = Some(
                value
                    .trim()
                    .parse::<u32>()
                    .context("priority 必须是非负整数")?,
            );
        } else if let Some(value) = line.strip_prefix("# enabled:") {
            enabled = value.trim().parse().context("enabled 必须是 true/false")?;
        } else if !line.is_empty() && !line.starts_with('#') {
            compile(line, "PROXY").with_context(|| format!("{}:{}", path.display(), index + 1))?;
            rules.push(line.to_string());
        }
    }
    if priority.is_none() {
        fs::write(path, format!("# priority: 0\n{text}"))?;
    }
    Ok((priority.unwrap_or(0), enabled, rules))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn separators_and_validation() {
        for line in [
            "chatgpt.com DOMAIN_SUFFIX DIRECT",
            "chatgpt.com,DOMAIN_SUFFIX,DIRECT",
            "chatgpt.com,   DOMAIN_SUFFIX\tDIRECT",
        ] {
            assert_eq!(
                compile(line, "节点选择").unwrap(),
                "DOMAIN-SUFFIX,chatgpt.com,DIRECT"
            );
        }
        assert!(compile("x DOMAIN_SUFFIX TAILSCALE", "P").is_err());
        assert!(compile("x INVALID DIRECT", "P").is_err());
    }
    #[test]
    fn missing_priority_is_injected_and_invalid_files_fail() {
        let path = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join(format!("../shell/tests/text-{}.rules", std::process::id()));
        fs::write(&path, "# user comment\nx DOMAIN PROXY\n").unwrap();
        let (priority, enabled, rules) = read(&path).unwrap();
        assert_eq!(priority, 0);
        assert!(enabled);
        assert_eq!(rules.len(), 1);
        assert!(fs::read_to_string(&path)
            .unwrap()
            .starts_with("# priority: 0"));
        fs::write(&path, "invalid line").unwrap();
        assert!(read(&path).is_err());
        fs::remove_file(path).unwrap();
    }
}
