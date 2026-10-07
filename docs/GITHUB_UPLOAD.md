# 上传这一版到 GitHub

准备日期：2026-10-07。源码包包括 Next.js 前端、FastAPI 后端、独立 Worker、数据库迁移、示例 PDF、三个角色素材、测试和运行文档。没有个人数据库、上传课件、会话、密钥、依赖和构建缓存；原学习数据留在原工程中。

## Mac 上最简单的方式

1. 解压 `Cicada-2026-10-07.zip`，打开里面的 `cicada-app` 文件夹。也可以直接使用原工程中的上传入口。
2. 双击 **上传到GitHub.command**。本机已安装 GitHub CLI；换电脑时请先安装 [GitHub CLI](https://cli.github.com/)。
3. 首次按提示在浏览器登录 GitHub。输入新仓库名称，例如 `cicada`；可见性直接回车为**私有**，只有输入 `public` 才公开。
4. 完成后窗口会显示仓库链接。

不需要手写 Git 命令，也不要把 ZIP 作为一个文件放进仓库。脚本会把包内源码以正常目录结构提交和上传，仓库首页能直接看到 README。上传代码不会自动部署网站。

macOS 如果没有直接执行入口，请在终端进入解压后的 `cicada-app`，运行：

```bash
bash 上传到GitHub.command
```

第一次操作需要联网并由你完成 GitHub 登录。脚本不接收或保存 GitHub 密钥，登录由官方 CLI 处理；依据 [gh auth login](https://cli.github.com/manual/gh_auth_login) 和 [gh repo create](https://cli.github.com/manual/gh_repo_create)。

## 文件和重试

上传前创建 `.github-upload/source-日期时间/` 干净源码副本，并在这个副本里建立 Git 提交。原工程的 Git 状态、课程文件和 SQLite 不变。副本目录被 `.gitignore` 排除；它本身不进入 ZIP 或 GitHub。

此入口用于**新建仓库的首次上传**。同名仓库已存在时会停止，不覆盖旧仓库；换一个名字即可。如果仓库已经创建、只有推送失败，窗口显示的源码副本会保留。在该副本中运行：

```bash
git remote -v
git push -u origin main
```

如果没有 origin，可先运行 `git remote add origin https://github.com/你的用户名/仓库名.git`。如果现有仓库已有提交，先停下来确认如何合并，不使用强制推送。

`RELEASE-MANIFEST.json` 列出每个交付文件和 SHA-256。打包扫描常见 API token 和私钥格式，发现疑似密钥会停止且只显示文件名；它不是完整的秘密检测产品。

重新打包：

```bash
python3 scripts/package_release.py --output ../Cicada-new-version.zip
```

仅检查上传准备，不联网、不创建仓库：

```bash
bash 上传到GitHub.command --dry-run
python3 -m unittest discover -s scripts/tests -v
```

本次实际执行：打包/排除规则、密钥阻断、符号链接阻断、离线提交准备和 ZIP 完整性已验证。尚未为用户创建或推送 GitHub 远程仓库；实际上传在你双击入口并登录、选择仓库后执行。
