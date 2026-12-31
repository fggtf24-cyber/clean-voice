//! GitHub Releases. Only check when an editor opens, never on the audio thread.
use sha2::{Digest, Sha256};
use std::io::Read;
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

const REPO: &str = "fggtf24-cyber/clean-voice";
const UA: &str = "clean-voice-updater";
const MAX_SIZE: u64 = 128 * 1024 * 1024;
const MAC: &str = "macOS-arm64.pkg";
const WIN: &str = "setup.exe";

#[derive(Clone, PartialEq, Debug)]
pub enum State {
    Checking,
    UpToDate,
    Available {
        version: String,
        url: String,
        digest: String,
        size: u64,
    },
    Downloading,
    Launched,
    Failed,
    DownloadFailed,
}

pub type Shared = Arc<Mutex<State>>;

pub fn state() -> Shared {
    static S: OnceLock<Shared> = OnceLock::new();
    S.get_or_init(|| {
        let s = Arc::new(Mutex::new(State::Checking));
        refresh(s.clone());
        s
    })
    .clone()
}

pub fn refresh(s: Shared) {
    *s.lock().unwrap() = State::Checking;
    std::thread::spawn(move || {
        let result = check().unwrap_or(State::Failed);
        *s.lock().unwrap() = result;
    });
}

fn parse(v: &str) -> Option<[u32; 3]> {
    let mut parts = v.split('.');
    let mut numbers = [0; 3];
    for n in &mut numbers {
        let p = parts.next()?;
        if !p.bytes().all(|b| b.is_ascii_digit()) {
            return None;
        }
        *n = p.parse().ok()?;
    }
    parts.next().is_none().then_some(numbers)
}

fn check() -> Option<State> {
    let suffix = if cfg!(all(target_os = "macos", target_arch = "aarch64")) {
        MAC
    } else if cfg!(windows) {
        WIN
    } else {
        return Some(State::UpToDate);
    };
    let url = format!("https://api.github.com/repos/{REPO}/releases/latest");
    let json = ureq::get(&url)
        .set("User-Agent", UA)
        .timeout(Duration::from_secs(12))
        .call()
        .ok()?
        .into_json()
        .ok()?;
    select(&json, suffix)
}

fn select(json: &serde_json::Value, suffix: &str) -> Option<State> {
    let tag = json["tag_name"].as_str()?;
    let version = tag.strip_prefix('v')?;
    if parse(version)? <= parse(env!("CARGO_PKG_VERSION"))? {
        return Some(State::UpToDate);
    }
    let name = format!("CleanVoice-{version}-{suffix}");
    let asset = json["assets"]
        .as_array()?
        .iter()
        .find(|a| a["name"] == name)?;
    let url = format!("https://github.com/{REPO}/releases/download/{tag}/{name}");
    let digest = asset["digest"].as_str()?.strip_prefix("sha256:")?;
    let size = asset["size"].as_u64()?;
    if asset["browser_download_url"] != url
        || !(1..=MAX_SIZE).contains(&size)
        || digest.len() != 64
        || !digest.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return None;
    }
    Some(State::Available {
        version: version.into(),
        url,
        digest: digest.into(),
        size,
    })
}

fn verified(mut reader: impl Read, size: u64, digest: &str) -> Option<Vec<u8>> {
    let mut data = Vec::with_capacity(size as usize);
    reader.by_ref().take(size + 1).read_to_end(&mut data).ok()?;
    if data.len() as u64 != size || format!("{:x}", Sha256::digest(&data)) != digest {
        return None;
    }
    Some(data)
}

pub fn install(s: Shared) {
    let mut state = s.lock().unwrap();
    let State::Available {
        url, digest, size, ..
    } = state.clone()
    else {
        return;
    };
    *state = State::Downloading;
    drop(state);
    std::thread::spawn(move || {
        let ok = (|| -> Option<bool> {
            let response = ureq::get(&url)
                .set("User-Agent", UA)
                .timeout(Duration::from_secs(180))
                .call()
                .ok()?;
            let data = verified(response.into_reader(), size, &digest)?;
            let stamp = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .ok()?
                .as_nanos();
            let dir = std::env::temp_dir().join(format!("CleanVoice-{stamp}"));
            std::fs::create_dir(&dir).ok()?;
            let path = dir.join(url.rsplit('/').next()?);
            std::fs::write(&path, data).ok()?;
            Some(crate::native::shell_open(path.to_str()?))
        })();
        *s.lock().unwrap() = if ok == Some(true) {
            State::Launched
        } else {
            State::DownloadFailed
        };
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn only_newer_matching_installers() {
        let assets: Vec<_> = [WIN, MAC].into_iter().map(|suffix| {
            let name = format!("CleanVoice-99.0.0-{suffix}");
            json!({"name": name, "size": 3, "digest": format!("sha256:{:x}", Sha256::digest(b"abc")),
                "browser_download_url": format!("https://github.com/{REPO}/releases/download/v99.0.0/{name}")})
        }).collect();
        let mut release = json!({"tag_name": "v99.0.0", "assets": assets});
        for suffix in [MAC, WIN] {
            let Some(State::Available {
                url, digest, size, ..
            }) = select(&release, suffix)
            else {
                panic!()
            };
            assert!(url.ends_with(suffix));
            assert!(verified(&b"abc"[..], size, &digest).is_some());
            for data in ["xyz", "ab", "abcd"] {
                assert!(verified(data.as_bytes(), size, &digest).is_none());
            }
        }
        release["assets"][1]["browser_download_url"] = json!("https://example.com/other.pkg");
        assert!(select(&release, MAC).is_none());
        release["assets"][1] = json!(null);
        assert!(select(&release, MAC).is_none());
        release["tag_name"] = json!("v99.0.0/../");
        assert!(select(&release, MAC).is_none());
        release["tag_name"] = json!(concat!("v", env!("CARGO_PKG_VERSION")));
        assert_eq!(select(&release, MAC), Some(State::UpToDate));
    }
}
