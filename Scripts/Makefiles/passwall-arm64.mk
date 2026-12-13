include $(TOPDIR)/rules.mk

PKG_NAME:={package}
PKG_VERSION:={version}
PKG_RELEASE:=1
PKG_SOURCE:={package}-{version}-{asset_id}.tar.gz
PKG_SOURCE_URL:=https://github.com/{repository}/releases/download/{tag}
PKG_SOURCE_URL_FILE:={asset}
PKG_HASH:={sha256}
PKG_LICENSE:=GPL-3.0-or-later
PKG_LICENSE_FILES:=LICENSE
PKG_BUILD_DIR:=$(BUILD_DIR)/{package}-{version}-{asset_id}

include $(INCLUDE_DIR)/package.mk

define Package/{package}
  SECTION:=net
  CATEGORY:=Network
  TITLE:={package} (official ARM64 stable release)
  URL:=https://github.com/{repository}
  DEPENDS:=@aarch64 @USE_MUSL +ca-bundle +kmod-inet-diag +kmod-netlink-diag +kmod-tun
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)
	tar -xzf $(DL_DIR)/$(PKG_SOURCE) -C $(PKG_BUILD_DIR) --strip-components=1
	test -s $(PKG_BUILD_DIR)/{package}
endef

define Build/Configure
endef

define Build/Compile
endef

define Package/{package}/install
	$(INSTALL_DIR) $(1)/usr/bin $(1)/usr/share/licenses/{package}
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/{package} $(1)/usr/bin/{package}
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/LICENSE $(1)/usr/share/licenses/{package}/LICENSE
endef

$(eval $(call BuildPackage,{package}))
