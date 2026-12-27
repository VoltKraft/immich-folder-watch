//! The fixed request shapes for the shipping access checker. Probe IDs never come from configuration.

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AccessRequest {
    ServerPing,
    ServerInfoPing,
    ServerInfo,
    Albums,
    EmptyAssetUpload,
    CreateAlbum,
    PutAlbumAssets,
    PostAlbumAssets,
    PutAlbumsAssets,
    PostAlbumsAssets,
    DownloadInvalidAsset,
    SearchAssets,
    TrashInvalidAsset,
    RemoveAlbumAssets,
    DeleteInvalidAlbum,
    UpdateInvalidAlbum,
}

impl AccessRequest {
    pub fn relative_path(self) -> &'static str {
        match self {
            Self::ServerPing => "server/ping",
            Self::ServerInfoPing => "server-info/ping",
            Self::ServerInfo => "server-info",
            Self::Albums | Self::CreateAlbum => "albums",
            Self::EmptyAssetUpload | Self::TrashInvalidAsset => "assets",
            Self::PutAlbumAssets | Self::PostAlbumAssets | Self::RemoveAlbumAssets => {
                "albums/not-a-valid-id/assets"
            }
            Self::PutAlbumsAssets | Self::PostAlbumsAssets => "albums/assets",
            Self::DownloadInvalidAsset => "assets/not-a-valid-id/original",
            Self::SearchAssets => "search/metadata",
            Self::DeleteInvalidAlbum | Self::UpdateInvalidAlbum => "albums/not-a-valid-id",
        }
    }

    pub fn method(self) -> &'static str {
        match self {
            Self::ServerPing
            | Self::ServerInfoPing
            | Self::ServerInfo
            | Self::Albums
            | Self::DownloadInvalidAsset => "GET",
            Self::EmptyAssetUpload
            | Self::CreateAlbum
            | Self::PostAlbumAssets
            | Self::PostAlbumsAssets
            | Self::SearchAssets => "POST",
            Self::PutAlbumAssets | Self::PutAlbumsAssets => "PUT",
            Self::RemoveAlbumAssets | Self::TrashInvalidAsset | Self::DeleteInvalidAlbum => {
                "DELETE"
            }
            Self::UpdateInvalidAlbum => "PATCH",
        }
    }

    /// UTF-8 JSON bytes where applicable. EmptyAssetUpload uses fresh empty multipart content.
    pub fn json_body(self) -> Option<&'static str> {
        match self {
            Self::CreateAlbum => Some("{}"),
            Self::PutAlbumAssets | Self::PostAlbumAssets | Self::RemoveAlbumAssets => {
                Some(r#"{"ids":["not-a-valid-id"]}"#)
            }
            Self::PutAlbumsAssets | Self::PostAlbumsAssets => {
                Some(r#"{"albumId":"not-a-valid-id","ids":["not-a-valid-id"]}"#)
            }
            Self::SearchAssets => Some(r#"{"isNotInAlbum":true,"size":1}"#),
            Self::TrashInvalidAsset => Some(r#"{"ids":["not-a-valid-id"],"force":false}"#),
            Self::UpdateInvalidAlbum => Some(r#"{"albumName":"probe"}"#),
            Self::ServerPing
            | Self::ServerInfoPing
            | Self::ServerInfo
            | Self::Albums
            | Self::EmptyAssetUpload
            | Self::DownloadInvalidAsset
            | Self::DeleteInvalidAlbum => None,
        }
    }
}
