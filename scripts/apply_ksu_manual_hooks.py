#!/usr/bin/env python3
"""
Apply KernelSU-Next (legacy) manual hooks and vendor build fixes
to the Realme UMS9230 5.4.254 kernel source tree.
"""

import os
import sys


def replace_once(path, target, replacement, label):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    if replacement in text:
        print(f"[SKIP] {label} already applied in {path}")
        return

    count = text.count(target)
    if count != 1:
        raise RuntimeError(
            f"[FAIL] {label} in {path}: expected 1 match, found {count}"
        )

    new_text = text.replace(target, replacement, 1)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_text)
    print(f"[OK] Applied {label} in {path}")


def main():
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <kernel_source_dir>")
        return 1

    kdir = sys.argv[1]
    p = lambda rel: os.path.join(kdir, rel)

    # 1. Fix missing return type on gpio_keys_button_enable_wakeup (leave disable_wakeup untouched)
    replace_once(
        p("drivers/input/keyboard/gpio_keys.c"),
        "\treturn 0;\n}\n\ngpio_keys_button_enable_wakeup(struct gpio_button_data *bdata)",
        "\treturn 0;\n}\n\nstatic int __maybe_unused\ngpio_keys_button_enable_wakeup(struct gpio_button_data *bdata)",
        "gpio_keys_button_enable_wakeup return type",
    )

    # 2. kernel/reboot.c — supercall hook
    replace_once(
        p("kernel/reboot.c"),
        "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,\n\t\tvoid __user *, arg)\n{\n\tstruct pid_namespace *pid_ns = task_active_pid_ns(current);\n\tchar buffer[256];\n\tint ret = 0;",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern int ksu_handle_sys_reboot(int magic1, int magic2, unsigned int cmd,\n\t\t\t\t void __user **arg);\n#endif\n\nSYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,\n\t\tvoid __user *, arg)\n{\n\tstruct pid_namespace *pid_ns = task_active_pid_ns(current);\n\tchar buffer[256];\n\tint ret = 0;\n\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\tksu_handle_sys_reboot(magic1, magic2, cmd, &arg);\n#endif",
        "ksu_handle_sys_reboot",
    )

    # 3. fs/exec.c — execve hook (guard NULL filename from do_execve_file)
    replace_once(
        p("fs/exec.c"),
        "static int __do_execve_file(int fd, struct filename *filename,\n\t\t\t    struct user_arg_ptr argv,\n\t\t\t    struct user_arg_ptr envp,\n\t\t\t    int flags, struct file *file)\n{\n\tchar *pathbuf = NULL;\n\tstruct linux_binprm *bprm;\n\tstruct files_struct *displaced;\n\tint retval;\n\n\tif (IS_ERR(filename))\n\t\treturn PTR_ERR(filename);",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern int ksu_handle_execveat(int *fd, struct filename **filename_ptr,\n\t\t\t       void *argv, void *envp, int *flags);\n#endif\n\nstatic int __do_execve_file(int fd, struct filename *filename,\n\t\t\t    struct user_arg_ptr argv,\n\t\t\t    struct user_arg_ptr envp,\n\t\t\t    int flags, struct file *file)\n{\n\tchar *pathbuf = NULL;\n\tstruct linux_binprm *bprm;\n\tstruct files_struct *displaced;\n\tint retval;\n\n\tif (IS_ERR(filename))\n\t\treturn PTR_ERR(filename);\n\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\tif (likely(filename))\n\t\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);\n#endif",
        "ksu_handle_execveat",
    )

    # 4. fs/open.c — faccessat hook
    replace_once(
        p("fs/open.c"),
        "long do_faccessat(int dfd, const char __user *filename, int mode)\n{\n\tconst struct cred *old_cred;\n\tstruct cred *override_cred;\n\tstruct path path;\n\tstruct inode *inode;\n\tint res;\n\tunsigned int lookup_flags = LOOKUP_FOLLOW;",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern int ksu_handle_faccessat(int *dfd, const char __user **filename_user,\n\t\t\t\tint *mode, int *flags);\n#endif\n\nlong do_faccessat(int dfd, const char __user *filename, int mode)\n{\n\tconst struct cred *old_cred;\n\tstruct cred *override_cred;\n\tstruct path path;\n\tstruct inode *inode;\n\tint res;\n\tunsigned int lookup_flags = LOOKUP_FOLLOW;\n\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n#endif",
        "ksu_handle_faccessat",
    )

    # 5. fs/stat.c — vfs_statx + newfstat/fstat64 init.rc stat proxy hooks
    replace_once(
        p("fs/stat.c"),
        "int vfs_statx(int dfd, const char __user *filename, int flags,\n\t      struct kstat *stat, u32 request_mask)\n{\n\tstruct path path;\n\tint error = -EINVAL;\n\tunsigned int lookup_flags = LOOKUP_FOLLOW | LOOKUP_AUTOMOUNT;",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern int ksu_handle_stat(int *dfd, const char __user **filename_user,\n\t\t\t   int *flags);\n#endif\n\nint vfs_statx(int dfd, const char __user *filename, int flags,\n\t      struct kstat *stat, u32 request_mask)\n{\n\tstruct path path;\n\tint error = -EINVAL;\n\tunsigned int lookup_flags = LOOKUP_FOLLOW | LOOKUP_AUTOMOUNT;\n\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\tksu_handle_stat(&dfd, &filename, &flags);\n#endif",
        "ksu_handle_stat",
    )

    replace_once(
        p("fs/stat.c"),
        "SYSCALL_DEFINE2(newfstat, unsigned int, fd, struct stat __user *, statbuf)\n{\n\tstruct kstat stat;\n\tint error = vfs_fstat(fd, &stat);\n\n\tif (!error)\n\t\terror = cp_new_stat(&stat, statbuf);\n\n\treturn error;\n}",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern void ksu_handle_newfstat_ret(unsigned int *fd,\n\t\t\t\t    struct stat __user **statbuf_ptr);\n#endif\n\nSYSCALL_DEFINE2(newfstat, unsigned int, fd, struct stat __user *, statbuf)\n{\n\tstruct kstat stat;\n\tint error = vfs_fstat(fd, &stat);\n\n\tif (!error) {\n\t\terror = cp_new_stat(&stat, statbuf);\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\t\tif (!error)\n\t\t\tksu_handle_newfstat_ret(&fd, &statbuf);\n#endif\n\t}\n\n\treturn error;\n}",
        "ksu_handle_newfstat_ret",
    )

    replace_once(
        p("fs/stat.c"),
        "SYSCALL_DEFINE2(fstat64, unsigned long, fd, struct stat64 __user *, statbuf)\n{\n\tstruct kstat stat;\n\tint error = vfs_fstat(fd, &stat);\n\n\tif (!error)\n\t\terror = cp_new_stat64(&stat, statbuf);\n\n\treturn error;\n}",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern void ksu_handle_fstat64_ret(unsigned long *fd,\n\t\t\t\t   struct stat64 __user **statbuf_ptr);\n#endif\n\nSYSCALL_DEFINE2(fstat64, unsigned long, fd, struct stat64 __user *, statbuf)\n{\n\tstruct kstat stat;\n\tint error = vfs_fstat(fd, &stat);\n\n\tif (!error) {\n\t\terror = cp_new_stat64(&stat, statbuf);\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\t\tif (!error)\n\t\t\tksu_handle_fstat64_ret(&fd, &statbuf);\n#endif\n\t}\n\n\treturn error;\n}",
        "ksu_handle_fstat64_ret",
    )

    # 6. fs/read_write.c — vfs_read init.rc proxy hook
    replace_once(
        p("fs/read_write.c"),
        "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n\tssize_t ret;",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern bool ksu_init_rc_hook;\nextern int ksu_handle_vfs_read(struct file **file_ptr, char __user **buf_ptr,\n\t\t\t       size_t *count_ptr, loff_t **pos);\n#endif\n\nssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n\tssize_t ret;\n\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\tif (unlikely(ksu_init_rc_hook))\n\t\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n#endif",
        "ksu_handle_vfs_read",
    )

    # 8. drivers/input/input.c — safe mode volume-down hook
    replace_once(
        p("drivers/input/input.c"),
        "void input_event(struct input_dev *dev,\n\t\t unsigned int type, unsigned int code, int value)\n{\n\tunsigned long flags;",
        "#ifdef CONFIG_KSU_MANUAL_HOOK\nextern bool ksu_input_hook;\nextern int ksu_handle_input_handle_event(unsigned int *type, unsigned int *code,\n\t\t\t\t\t int *value);\n#endif\n\nvoid input_event(struct input_dev *dev,\n\t\t unsigned int type, unsigned int code, int value)\n{\n\tunsigned long flags;\n\n#ifdef CONFIG_KSU_MANUAL_HOOK\n\tif (unlikely(ksu_input_hook))\n\t\tksu_handle_input_handle_event(&type, &code, &value);\n#endif",
        "ksu_handle_input_handle_event",
    )

    # 9. fs/namespace.c & fs/internal.h — add can_umount + path_umount BEFORE parallel make
    #    (prevents race where fs/namespace.o compiles before KernelSU-Next Kbuild sed runs)
    replace_once(
        p("fs/namespace.c"),
        "static bool is_mnt_ns_file(struct dentry *dentry)",
        "static int can_umount(const struct path *path, int flags)\n{\n\tstruct mount *mnt = real_mount(path->mnt);\n\n\tif (flags & ~(MNT_FORCE | MNT_DETACH | MNT_EXPIRE | UMOUNT_NOFOLLOW))\n\t\treturn -EINVAL;\n\tif (!may_mount())\n\t\treturn -EPERM;\n\tif (path->dentry != path->mnt->mnt_root)\n\t\treturn -EINVAL;\n\tif (!check_mnt(mnt))\n\t\treturn -EINVAL;\n\tif (mnt->mnt.mnt_flags & MNT_LOCKED)\n\t\treturn -EINVAL;\n\tif (flags & MNT_FORCE && !capable(CAP_SYS_ADMIN))\n\t\treturn -EPERM;\n\treturn 0;\n}\n\nint path_umount(struct path *path, int flags)\n{\n\tstruct mount *mnt = real_mount(path->mnt);\n\tint ret;\n\n\tret = can_umount(path, flags);\n\tif (!ret)\n\t\tret = do_umount(mnt, flags);\n\tdput(path->dentry);\n\tmntput_no_expire(mnt);\n\treturn ret;\n}\n\nstatic bool is_mnt_ns_file(struct dentry *dentry)",
        "can_umount + path_umount in fs/namespace.c",
    )

    replace_once(
        p("fs/internal.h"),
        "extern void __init mnt_init(void);",
        "extern void __init mnt_init(void);\nint path_umount(struct path *path, int flags);",
        "path_umount declaration in fs/internal.h",
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
