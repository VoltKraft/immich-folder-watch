//! Keep the IP origin for HTTP and TLS while selecting the IPv6 link for TCP.
use crate::Error;
use reqwest::{ClientBuilder, Url};
use std::net::{Ipv6Addr, SocketAddrV6};

pub(crate) struct ServerUrl {
    pub(crate) url: Url,
    pub(crate) interface: Option<Interface>,
}

#[derive(Debug, PartialEq, Eq)]
pub(crate) enum Interface {
    #[cfg(target_os = "linux")]
    Name(String),
    Address(SocketAddrV6),
}

impl Interface {
    fn for_zone(ip: Ipv6Addr, zone: &str) -> Result<Self, Error> {
        // System.Net passes the zone literally to the OS. "%253" selects
        // interface 253, whereas "%003" selects interface 3.
        if !zone.is_empty() && zone.bytes().all(|b| b.is_ascii_digit()) {
            let index = zone
                .parse::<std::num::NonZeroU32>()
                .map_err(|_| Error::Origin)?;
            return Ok(Self::Address(SocketAddrV6::new(ip, 0, 0, index.get())));
        }
        #[cfg(target_os = "linux")]
        if !zone.is_empty()
            && zone.len() < libc::IF_NAMESIZE
            && zone
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"-_.~".contains(&b))
        {
            return Ok(Self::Name(zone.to_owned()));
        }
        Err(Error::Origin)
    }
}

impl ServerUrl {
    pub(crate) fn parse(text: &str) -> Result<Self, Error> {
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
        Self::link_local(text)
    }

    fn link_local(text: &str) -> Result<Self, Error> {
        let (scheme, address) = text.split_once("://").ok_or(Error::Origin)?;
        if !scheme.eq_ignore_ascii_case("https") && !scheme.eq_ignore_ascii_case("http") {
            return Err(Error::Origin);
        }
        let (literal, suffix) = address
            .strip_prefix('[')
            .and_then(|s| s.split_once(']'))
            .ok_or(Error::Origin)?;
        let (ip, zone) = literal.split_once('%').ok_or(Error::Origin)?;
        let ip = ip.parse::<Ipv6Addr>().map_err(|_| Error::Origin)?;
        if !hyper_util::client::legacy::connect::dns::resolves_ipv6_scope(ip)
            || !(suffix.is_empty() || suffix.starts_with(['/', ':']))
        {
            return Err(Error::Origin);
        }
        let interface = Interface::for_zone(ip, zone)?;
        let url = Url::parse(&format!("{scheme}://[{ip}]{suffix}")).map_err(|_| Error::Origin)?;
        if url.host_str() != Some(&format!("[{ip}]"))
            || !url.username().is_empty()
            || url.password().is_some()
        {
            return Err(Error::Origin);
        }
        Ok(Self {
            url,
            interface: Some(interface),
        })
    }
}

pub(super) fn bind_interface(
    builder: ClientBuilder,
    interface: Option<Interface>,
    proxied: bool,
) -> Result<ClientBuilder, Error> {
    let Some(interface) = interface else {
        return Ok(builder);
    };
    if proxied {
        // A proxy cannot select an interface in this process's network namespace.
        return Err(Error::Origin);
    }
    Ok(match interface {
        #[cfg(target_os = "linux")]
        Interface::Name(name) => builder.interface(&name),
        // The connector uses the scoped address, including on reconnect. A
        // rename or reuse of the interface name cannot redirect this client.
        Interface::Address(addr) => builder.resolve(&addr.ip().to_string(), addr.into()),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[cfg(target_os = "linux")]
    fn a_named_zone_selects_one_link_without_changing_the_wire_origin() {
        let endpoint = ServerUrl::parse("https://[fe80:0:0:0::a%lan-2]:444/base/api").unwrap();
        assert_eq!(endpoint.interface, Some(Interface::Name("lan-2".into())));
        assert_eq!(endpoint.url.as_str(), "https://[fe80::a]:444/base/api");
        assert!(bind_interface(reqwest::Client::builder(), endpoint.interface, true).is_err());
        assert_eq!(
            ServerUrl::parse("http://[fe80::a%25lan-2]/api")
                .unwrap()
                .interface,
            Some(Interface::Name("25lan-2".into()))
        );
    }

    #[test]
    fn numeric_zones_select_the_socket_scope_and_keep_the_ip_authority() {
        for (zone, index) in [("3", 3), ("003", 3), ("253", 253)] {
            let endpoint = ServerUrl::parse(&format!("https://[fe80::a%{zone}]:444/api")).unwrap();
            let ip = "fe80::a".parse().unwrap();
            assert_eq!(endpoint.url.as_str(), "https://[fe80::a]:444/api");
            assert_eq!(
                endpoint.interface,
                Some(Interface::Address(SocketAddrV6::new(ip, 0, 0, index)))
            );
            assert!(bind_interface(reqwest::Client::builder(), endpoint.interface, true).is_err());
        }
    }

    #[test]
    fn refuse_ambiguous_scopes_and_authorities() {
        for spelling in [
            "http://[fe80::a%0]/api",
            "http://[fe80::a%4294967296]/api",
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
