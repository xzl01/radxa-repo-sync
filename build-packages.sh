#!/bin/bash
#
# Build DEB and RPM packages for sync-mirror
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERSION="2.0.0"
PKG_NAME="sync-mirror"
BUILD_DIR="${SCRIPT_DIR}/build"

echo "========================================"
echo "  Building ${PKG_NAME} v${VERSION}"
echo "========================================"

# Clean previous builds
rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}"

#######################################
# Build DEB package
#######################################
build_deb() {
    echo ""
    echo "[INFO] Building DEB package..."
    
    DEB_DIR="${BUILD_DIR}/deb/${PKG_NAME}_${VERSION}"
    
    # Create directory structure
    mkdir -p "${DEB_DIR}/DEBIAN"
    mkdir -p "${DEB_DIR}/opt/sync-mirror"
    mkdir -p "${DEB_DIR}/etc/sync-mirror"
    mkdir -p "${DEB_DIR}/lib/systemd/system"
    
    # Copy DEBIAN files
    cp "${SCRIPT_DIR}/packaging/deb/DEBIAN/control" "${DEB_DIR}/DEBIAN/"
    cp "${SCRIPT_DIR}/packaging/deb/DEBIAN/postinst" "${DEB_DIR}/DEBIAN/"
    cp "${SCRIPT_DIR}/packaging/deb/DEBIAN/prerm" "${DEB_DIR}/DEBIAN/"
    chmod 755 "${DEB_DIR}/DEBIAN/postinst"
    chmod 755 "${DEB_DIR}/DEBIAN/prerm"
    
    # Copy application files
    cp "${SCRIPT_DIR}/sync.py" "${DEB_DIR}/opt/sync-mirror/"
    cp "${SCRIPT_DIR}/sync.sh" "${DEB_DIR}/opt/sync-mirror/"
    chmod 755 "${DEB_DIR}/opt/sync-mirror/sync.py"
    chmod 755 "${DEB_DIR}/opt/sync-mirror/sync.sh"
    
    # Copy config example
    cp "${SCRIPT_DIR}/repos.txt" "${DEB_DIR}/etc/sync-mirror/repos.txt.example"
    
    # Create symlink for repos.txt (will point to /etc/sync-mirror/repos.txt)
    ln -sf /etc/sync-mirror/repos.txt "${DEB_DIR}/opt/sync-mirror/repos.txt"
    
    # Copy systemd files
    cp "${SCRIPT_DIR}/sync-mirror.service" "${DEB_DIR}/lib/systemd/system/"
    cp "${SCRIPT_DIR}/sync-mirror.timer" "${DEB_DIR}/lib/systemd/system/"
    
    # Build package
    dpkg-deb --build "${DEB_DIR}" "${BUILD_DIR}/${PKG_NAME}_${VERSION}_all.deb"
    
    echo "[INFO] DEB package built: ${BUILD_DIR}/${PKG_NAME}_${VERSION}_all.deb"
}

#######################################
# Build RPM package
#######################################
build_rpm() {
    echo ""
    echo "[INFO] Building RPM package..."
    
    RPM_BUILD_DIR="${BUILD_DIR}/rpmbuild"
    
    # Create RPM build structure
    mkdir -p "${RPM_BUILD_DIR}"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
    
    # Create source tarball
    TARBALL_DIR="${RPM_BUILD_DIR}/SOURCES/${PKG_NAME}-${VERSION}"
    mkdir -p "${TARBALL_DIR}"
    
    cp "${SCRIPT_DIR}/sync.py" "${TARBALL_DIR}/"
    cp "${SCRIPT_DIR}/sync.sh" "${TARBALL_DIR}/"
    cp "${SCRIPT_DIR}/repos.txt" "${TARBALL_DIR}/"
    cp "${SCRIPT_DIR}/sync-mirror.service" "${TARBALL_DIR}/"
    cp "${SCRIPT_DIR}/sync-mirror.timer" "${TARBALL_DIR}/"
    
    tar -czf "${RPM_BUILD_DIR}/SOURCES/${PKG_NAME}-${VERSION}.tar.gz" \
        -C "${RPM_BUILD_DIR}/SOURCES" "${PKG_NAME}-${VERSION}"
    rm -rf "${TARBALL_DIR}"
    
    # Copy spec file
    cp "${SCRIPT_DIR}/packaging/rpm/sync-mirror.spec" "${RPM_BUILD_DIR}/SPECS/"
    
    # Build RPM
    rpmbuild --define "_topdir ${RPM_BUILD_DIR}" -bb "${RPM_BUILD_DIR}/SPECS/sync-mirror.spec"
    
    # Copy result
    cp "${RPM_BUILD_DIR}"/RPMS/noarch/*.rpm "${BUILD_DIR}/"
    
    echo "[INFO] RPM package built: ${BUILD_DIR}/${PKG_NAME}-${VERSION}-1.*.noarch.rpm"
}

#######################################
# Main
#######################################

# Check for required tools
if command -v dpkg-deb &> /dev/null; then
    build_deb
else
    echo "[WARN] dpkg-deb not found, skipping DEB build"
fi

if command -v rpmbuild &> /dev/null; then
    build_rpm
else
    echo "[WARN] rpmbuild not found, skipping RPM build"
fi

echo ""
echo "========================================"
echo "[INFO] Build complete!"
echo "Packages are in: ${BUILD_DIR}/"
ls -la "${BUILD_DIR}"/*.deb "${BUILD_DIR}"/*.rpm 2>/dev/null || true
echo "========================================"
