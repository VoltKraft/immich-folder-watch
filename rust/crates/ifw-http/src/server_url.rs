//! Preserve the IP origin while a direct Linux socket selects its IPv6 link.
use crate::Error;
use reqwest::{ClientBuilder, Url};

pub(crate) struct ServerUrl<'a> {
    pub(crate) url: Url,
    pub(crate) interface: Option<&'a str>,
}

impl<'a> ServerUrl<'a> {
    pub(crate) fn parse(text: &'a str) -> Result<Self, Error> {
        if text.chars().any(|c| c.is_ascii_control()) {
            return Err(Error::Origin);
        }
        if let Ok(url) = Url::parse(text) {
            if !url.username().is_empty() || url.password().is_some() {
                return Err(Error::Origin);
            }
            return Ok(Self {
                url,
                interface: None,
            });
        }
        #[cfg(target_os = "linux")]
        return Self::link_local(text);
        #[cfg(not(target_os = "linux"))]
        Err(Error::Origin)
    }

    #[cfg(target_os = "linux")]
    fn link_local(text: &'a str) -> Result<Self, Error> {
        let (scheme, address) = text.split_once("://").ok_or(Error::Origin)?;
        if !scheme.eq_ignore_ascii_case("https") && !scheme.eq_ignore_ascii_case("http") {
            return Err(Error::Origin);
        }
        let (literal, suffix) = address
            .strip_prefix('[')
            .and_then(|s| s.split_once(']'))
            .ok_or(Error::Origin)?;
        let (ip, zone) = literal.split_once('%').ok_or(Error::Origin)?;
        let ip = ip
            .parse::<std::net::Ipv6Addr>()
            .map_err(|_| Error::Origin)?;
        if !ip.is_unicast_link_local() || !(suffix.is_empty() || suffix.starts_with(['/', ':'])) {
            return Err(Error::Origin);
        }
        // System.Net passes the zone literally to the OS. "%25eth0" designates
        // "25eth0". SO_BINDTODEVICE accepts a name, not a numeric interface index.
        if zone.is_empty()
            || zone.len() >= libc::IF_NAMESIZE
            || zone.bytes().all(|b| b.is_ascii_digit())
            || !zone
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"-_.~".contains(&b))
        {
            return Err(Error::Origin);
        }
        let url = Url::parse(&format!("{scheme}://[{ip}]{suffix}")).map_err(|_| Error::Origin)?;
        if url.host_str() != Some(&format!("[{ip}]"))
            || !url.username().is_empty()
            || url.password().is_some()
        {
            return Err(Error::Origin);
        }
        Ok(Self {
            url,
            interface: Some(zone),
        })
    }
}

pub(super) fn bind_interface(
    builder: ClientBuilder,
    interface: Option<&str>,
    proxied: bool,
) -> Result<ClientBuilder, Error> {
    let Some(name) = interface else {
        return Ok(builder);
    };
    if proxied {
        // A proxy cannot select an interface in this process's network namespace.
        return Err(Error::Origin);
    }
    #[cfg(target_os = "linux")]
    {
        Ok(builder.interface(name))
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = name;
        Err(Error::Origin)
    }
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;

    #[test]
    fn a_named_zone_selects_one_link_without_changing_the_wire_origin() {
        let endpoint = ServerUrl::parse("https://[fe80:0:0:0::a%lan-2]:444/base/api").unwrap();
        assert_eq!(endpoint.interface, Some("lan-2"));
        assert_eq!(endpoint.url.as_str(), "https://[fe80::a]:444/base/api");
        assert!(bind_interface(reqwest::Client::builder(), endpoint.interface, true).is_err());
        assert_eq!(
            ServerUrl::parse("http://[fe80::a%25lan-2]/api")
                .unwrap()
                .interface,
            Some("25lan-2")
        );
    }

    #[test]
    fn refuse_ambiguous_scopes_and_authorities() {
        for spelling in [
            "http://[fe80::a%3]/api",
            "http://[fe80::a%]/api",
            "http://[fe80::a%lan%32]/api",
            "http://[fe80::a%lan/2]/api",
            "http://[fe80::a%lan\n2]/api",
            "http://[2001:db8::1%lan2]/api",
            "http://user@[fe80::a%lan2]/api",
            "http://[fe80::a%lan2]:80@other/api",
        ] {
            assert!(ServerUrl::parse(spelling).is_err(), "{spelling:?}");
        }
    }
}
