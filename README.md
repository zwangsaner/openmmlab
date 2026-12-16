# OpenMMLab

[default.xml](default.xml) 跟踪四个 fork 的 `dev` 分支，管理仓库本身使用 `main`。日常修改提交到 `dev`。

**完整的 `repo sync` 会自动推送到个人 fork 的 `main`。** [Repo](https://gerrit.googlesource.com/git-repo/) 先按清单同步 `origin/dev`，再运行 [post-sync.py](post-sync.py)。钩子并行抓取官方分支，只将 `main` 快进到 `upstream/main`，不把上游代码合入 `dev`，也不推送 `dev` 或标签。

| 本地目录 | 个人 fork `origin` | 官方仓库 `upstream` |
| --- | --- | --- |
| `mmengine/` | [zwangsaner/mmengine](https://github.com/zwangsaner/mmengine) | [open-mmlab/mmengine](https://github.com/open-mmlab/mmengine) |
| `mmcv/` | [zwangsaner/mmcv](https://github.com/zwangsaner/mmcv) | [open-mmlab/mmcv](https://github.com/open-mmlab/mmcv) |
| `mmdetection/` | [zwangsaner/mmdetection](https://github.com/zwangsaner/mmdetection) | [open-mmlab/mmdetection](https://github.com/open-mmlab/mmdetection) |
| `mmdetection3d/` | [zwangsaner/mmdetection3d](https://github.com/zwangsaner/mmdetection3d) | [open-mmlab/mmdetection3d](https://github.com/open-mmlab/mmdetection3d) |

## 首次同步

准备好 Git 和 [Repo 启动器](https://source.android.com/docs/setup/start/requirements#install-repo)。钩子需要 Repo 2.57 或更新版本。抓取使用 HTTPS，推送需要对这些 fork 有写权限的 GitHub SSH 密钥。

```bash
mkdir openmmlab
cd openmmlab
repo init -u https://github.com/zwangsaner/openmmlab.git -b main --no-clone-bundle
repo sync
```

首次在终端同步时，Repo 会询问是否允许运行 [post-sync.py](post-sync.py)。确认信任该清单后，输入 `always` 可在这个工作区记住选择，输入 `yes` 仅允许运行一次。非交互环境可在审阅脚本后使用 `repo sync --verify`，显式允许本次运行。详见 [Repo 钩子授权说明](https://gerrit.googlesource.com/git-repo/+/HEAD/docs/repo-hooks.md#approvals)。

Repo 会把管理仓库检出到 `.openmmlab-hooks/`。钩子会补齐缺失的 `upstream`，保留已配置的地址，并在同步成功后为新工作区建立跟踪 `origin/main` 的本地 `main`。

新工作区首次同步后通常处于分离 HEAD 状态。要在全新检出中开始开发，执行一次以下命令。

```bash
repo forall -g forks -e -c 'git switch -c dev --track origin/dev'
```

如果还要在工作区根目录编辑清单，把建目录的 `mkdir openmmlab` 换成 `git clone git@github.com:zwangsaner/openmmlab.git`。根目录的 Git 仓库管理清单、钩子和说明，各项目分别提交。

## 日常开发

请在 `dev` 上运行 `repo sync`。如果切到本地 `main` 查看代码，请先切回 `dev`。Repo 会先按清单处理当前分支，之后才运行钩子。

```bash
repo status
repo sync

# 比较个人 fork 与官方主分支。两列均为 0 表示一致
repo forall -g forks -p -c 'git rev-list --left-right --count origin/main...upstream/main'

# 查看 dev 相对官方 main 的个人提交
git -C mmengine log --oneline upstream/main..dev

# 在 mmengine 里提交修改后，推送个人开发分支
git -C mmengine push origin dev
```

| 命令 | 钩子行为 |
| --- | --- |
| `repo sync` | 抓取上游，自动快进并推送符合条件的 `main` |
| `repo sync -n`、`repo sync mmengine`、`repo sync -g forks` | 只抓取已检出项目的上游，不改本地 `main`，不推送 |
| `repo sync -l` | 离线运行，不抓取、不推送 |
| `repo sync --no-verify` | 跳过整个钩子 |

## 快进条件和异常处理

只有清单中标记为 `forks,sync-main` 的项目才会自动更新主分支。钩子核对官方来源、个人 fork 的拉取和推送地址，并确认本地及远端 `main` 都是官方目标提交的祖先或已与之相同。

需要更新时，钩子先向 fork 的 `main` 正常推送本次抓取的官方提交，再核对并更新本地 `main`，全程不切换分支、不强推。已经一致的仓库不会重复推送。

如果主分支有独立提交、在某个工作树中被检出、远端地址不匹配，或抓取和推送失败，钩子会输出警告并继续处理其他仓库。即使 Repo 显示同步成功，也请留意每个项目的结果。以 MMEngine 为例，可用以下命令检查差异，处理后再运行 `repo sync`。

```bash
git -C mmengine remote -v
git -C mmengine log --left-right --oneline main...upstream/main
git -C mmengine log --left-right --oneline origin/main...upstream/main
```

## 添加 fork

例如，将 `open-mmlab/mmsegmentation` 以原名 fork 到 `zwangsaner` 后，先从该 fork 的主分支创建远端 `dev`，再在 [default.xml](default.xml) 的其他 fork 旁添加一行。

```xml
<project name="mmsegmentation" groups="forks" />
```

只指定 `groups="forks"` 时，钩子会配置并抓取 `https://github.com/open-mmlab/mmsegmentation.git`。确认要自动快进并推送该 fork 的 `main` 后，改为 `groups="forks,sync-main"`。同时在 `.gitignore` 中加入 `/mmsegmentation/`，避免误提交检出目录。

把清单提交并推送到 `main` 后，已有工作区直接运行 `repo sync` 即可。Repo 从远端更新 `.repo/manifests`，根目录中尚未推送的清单改动不会生效。
