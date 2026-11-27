%global kver 4.18.0-348.el8.x86_64
%global debug_package %{nil}
%global _rpmformat 4
%global _binary_payload w9.gzdio
%global _binary_filedigest_algorithm 8
%global _source_filedigest_algorithm 8
%global __strip /bin/true
%global __objdump /bin/true

Name:           igc-i226
Version:        0.0.1
Release:        3.el8
Summary:        Intel I226-V igc driver for kernel %{kver}
License:        GPLv2
BuildArch:      x86_64
AutoReqProv:    no

%description
Precompiled Intel I226-V (PCI 8086:125c) igc driver for the original
CentOS 8.5 kernel 4.18.0-348.el8.x86_64. No compilation is required.

CentOS 8.5 already ships an igc module with the 125c alias inside the
initramfs, so this package also rebuilds the initramfs; otherwise the
in-box module loads first, fails probe with -2, and holds the module name.

Build it from the directory that contains the compiled igc.ko:

    rpmbuild -bb --define "_specdir $PWD" igc-i226.spec

%prep

%build

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}/lib/modules/%{kver}/extra
mkdir -p %{buildroot}/etc/modules-load.d
install -m 0644 '%{_specdir}/igc.ko' \
    %{buildroot}/lib/modules/%{kver}/extra/igc.ko
printf 'igc\n' > %{buildroot}/etc/modules-load.d/igc.conf

%pre
if [ "$(uname -r)" != "%{kver}" ]; then
    echo "This package requires running kernel %{kver}." >&2
    echo "Current kernel is $(uname -r)." >&2
    exit 1
fi

%post
/sbin/depmod -a %{kver}
if [ -d /sys/module/igc ]; then
    if ! /sbin/modprobe -r igc >/dev/null 2>&1; then
        echo "The running igc module is busy; the new driver will activate after reboot." >&2
    fi
fi
/sbin/modprobe igc >/dev/null 2>&1 || :

initramfs=/boot/initramfs-%{kver}.img
if [ -f "$initramfs" ] && [ -x /usr/bin/dracut ]; then
    if [ ! -f "${initramfs}.igc-i226.bak" ]; then
        /usr/bin/cp -p "$initramfs" "${initramfs}.igc-i226.bak"
    fi
    if ! /usr/bin/dracut --force --add-drivers igc "$initramfs" %{kver}; then
        /usr/bin/cp -p "${initramfs}.igc-i226.bak" "$initramfs"
        echo "Failed to update initramfs; the original image was restored." >&2
        exit 1
    fi
fi

%postun
if [ "$1" -eq 0 ]; then
    /sbin/depmod -a %{kver}
    initramfs=/boot/initramfs-%{kver}.img
    if [ -f "$initramfs" ] && [ -x /usr/bin/dracut ]; then
        /usr/bin/dracut --force --add-drivers igc "$initramfs" %{kver} || \
            echo "Failed to rebuild initramfs after removal; restore ${initramfs}.igc-i226.bak if needed." >&2
    fi
fi

%files
%defattr(0644,root,root,-)
/lib/modules/%{kver}/extra/igc.ko
/etc/modules-load.d/igc.conf
