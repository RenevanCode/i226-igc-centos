# Intel I226-V (8086:125c) igc driver for CentOS 7.9 / 8.5

在**不更换、不升级内核**的前提下，让 CentOS 7.9 与 CentOS 8.5 的原生内核识别 Intel I226-V 2.5G 网卡。

驱动基于各系统自带的 kernel SRPM 中的 `drivers/net/ethernet/intel/igc` 做最小补丁，保持与目标内核 ABI 一致。

## 支持的硬件与系统

| 项目 | CentOS 7.9 | CentOS 8.5 |
|---|---|---|
| 内核 | `3.10.0-1160.el7.x86_64` | `4.18.0-348.el8.x86_64` |
| 设备 ID | `8086:125c`（I226-V） | `8086:125c`（I226-V） |
| 实测子系统 | `1043:8867`（ASUS） | `1043:8867`（ASUS） |
| 实卡 PHY ID | `0x67C9DC50` | `0x67C9DC50` |
| RPM | `igc-i226-0.0.1-1.el7.x86_64.rpm` | `igc-i226-0.0.1-3.el8.x86_64.rpm` |

驱动是**按内核版本编译的二进制模块**，只能在上述对应内核上加载，不能跨系统或跨内核版本使用。

## 背景：为什么原生驱动认不出来

CentOS 7.9 与 8.5 的原生 `igc` 把 PHY ID 硬编码为 `I225_I_PHY_ID = 0x67C9DC00`，而 I226-V 实际读到的是 `0x67C9DC50`（低 8 位是 revision）。于是在 `igc_init_phy_params_base()` 的 `switch (phy->id)` 中落入 `default`，返回 `-IGC_ERR_PHY`，`probe` 失败：

```text
igc: probe of 0000:0a:00.0 failed with error -2
```

`-2` 就是 `-IGC_ERR_PHY`。修复方式是不再比对 PHY ID，因为 `mac.type == igc_i225` 已经表明它属于同一代芯片。

两个系统的差别：

- **CentOS 7.9**：原生设备表没有 `125c`，需要补设备 ID、`pci_device_id` 表项和 `igc_get_invariants` 分支。
- **CentOS 8.5**：原生设备表已包含 `125c`，只需要解除 PHY ID 校验；但原生模块被打包进 initramfs，安装后必须重建 initramfs，否则开机时旧模块先加载并占住模块名。

## 仓库结构

```text
i226-igc-centos/
├── patches/
│   ├── 0001-igc-add-i226-v-support-el7.patch   # 相对 3.10.0-1160.el7 原始 igc
│   └── 0001-igc-add-i226-v-support-el8.patch   # 相对 4.18.0-348.el8 原始 igc
├── centos7.9/
│   ├── src/                    # 补丁后的驱动源码（外部模块形式）
│   ├── igc-i226.spec           # CentOS 7.9 打包脚本
│   └── igc-i226-0.0.1-1.el7.x86_64.rpm
├── centos8.5/
│   ├── src/
│   ├── igc-i226.spec           # CentOS 8.5 打包脚本（含 initramfs 重建）
│   └── igc-i226-0.0.1-3.el8.x86_64.rpm
└── LICENSE                     # GPL-2.0
```

## 安装

把对应系统的 RPM 上传到目标机，然后：

```bash
cd /root
rpm -Uvh igc-i226-0.0.1-1.el7.x86_64.rpm     # CentOS 7.9
rpm -Uvh igc-i226-0.0.1-3.el8.x86_64.rpm     # CentOS 8.5
```

安装包会：

- 校验当前运行内核，不匹配则拒绝安装
- 安装模块到 `/lib/modules/$(uname -r)/extra/igc.ko`
- 执行 `depmod`
- 写入 `/etc/modules-load.d/igc.conf`，保证开机自动加载
- CentOS 8.5 额外重建 initramfs，并备份原镜像为 `initramfs-*.img.igc-i226.bak`

无需 `gcc`、`make`、`kernel-devel`，也无需联网。

## 验证

```bash
# 磁盘上的模块文件
modinfo -F filename igc
modinfo igc | grep -Ei 'vermagic|125c'

# 内存中真正加载的模块
cat /sys/module/igc/srcversion

# 设备绑定情况
lspci -s 0a:00.0 -nnk

# 网口与链路
ip link
ethtool enp10s0
dmesg | grep -i igc
```

判断要点：

- `modinfo -F filename` 应指向 `/lib/modules/<内核>/extra/igc.ko`
- `modinfo -F srcversion igc` 与 `/sys/module/igc/srcversion` 必须一致；不一致说明仍在运行旧模块
- `lspci` 应显示 `Kernel driver in use: igc`
- `ethtool` 中 `Link detected: yes`，对端支持时 `Speed` 为 `2500Mb/s`
- 日志中应出现 `PHY ID: 0x67c9dc50`，且不再有 `probe ... failed with error -2`

CentOS 8.5 安装后重启前建议先确认：

```bash
lsinitrd /boot/initramfs-$(uname -r).img | grep igc
```

应看到 `.../extra/igc.ko`，而不是 `.../kernel/drivers/net/ethernet/intel/igc/igc.ko.xz`。

## 从源码编译

需要与运行内核完全一致的 `kernel-devel`、`gcc`、`make`、`elfutils-libelf-devel`。

```bash
cd centos7.9/src        # 或在 centos8.5/src
make
ls -l igc.ko
modinfo igc.ko | grep -Ei 'vermagic|125c'
```

临时加载测试（不安装）：

```bash
if lsmod | grep -q '^igc'; then rmmod igc; fi
insmod ./igc.ko
dmesg | grep -i igc | tail -n 20
```

## 应用补丁到内核源码树

如果能取得对应版本的 kernel 源码：

```bash
tar -xf linux-<内核版本>.tar.xz
cd linux-<内核版本>
patch -p1 < ../patches/0001-igc-add-i226-v-support-el7.patch
```

补丁只改动 `drivers/net/ethernet/intel/igc/` 下的 `.c` / `.h` 文件，不涉及 `Makefile`。

## 重新打包 RPM

在存放编译产物 `igc.ko` 的目录中执行：

```bash
rpmbuild -bb --define "_specdir $PWD" igc-i226.spec
```

## 卸载

```bash
rpm -e igc-i226
```

CentOS 8.5 卸载时会重新生成 initramfs。如需恢复安装前的启动镜像：

```bash
cp -p /boot/initramfs-$(uname -r).img.igc-i226.bak /boot/initramfs-$(uname -r).img
```

## 注意事项

- 解除 PHY ID 校验意味着接受同代任意 revision 的 PHY。换用其他 I225/I226 变体时应重新确认实际 PHY ID 与 2.5G 协商结果。
- `2.5G` 自动协商分支现在对所有 `igc_i225` 类型生效，需要配合对端设备验证。
- 外部模块未签名，加载后内核会被标记为 `tainted`，属正常提示。
- 仓库不包含 kernel SRPM（单文件超过 GitHub 的 100 MB 限制），可从 CentOS Vault 获取。

## 许可

驱动代码来自 CentOS 内核源码中的 Intel `igc` 驱动，遵循 GPL-2.0，见 [LICENSE](LICENSE)。

Intel、CentOS 为各自所有者的商标，本项目与 Intel 或 Red Hat 无隶属关系。
