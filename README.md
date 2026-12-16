# OpenMMLab

用 [Repo](https://gerrit.googlesource.com/git-repo/) 同步四个 OpenMMLab fork，并自动配置官方 `upstream`。
[default.xml](default.xml) 跟踪各 fork 的 `main` 分支。每个项目都有独立的 Git 历史，`origin` 通过 HTTPS 拉取、SSH 推送。

| 本地目录 | 个人 fork `origin` | 官方仓库 `upstream` |
| --- | --- | --- |
| `mmengine/` | [zwangsaner/mmengine](https://github.com/zwangsaner/mmengine) | [open-mmlab/mmengine](https://github.com/open-mmlab/mmengine) |
| `mmcv/` | [zwangsaner/mmcv](https://github.com/zwangsaner/mmcv) | [open-mmlab/mmcv](https://github.com/open-mmlab/mmcv) |
| `mmdetection/` | [zwangsaner/mmdetection](https://github.com/zwangsaner/mmdetection) | [open-mmlab/mmdetection](https://github.com/open-mmlab/mmdetection) |
| `mmdetection3d/` | [zwangsaner/mmdetection3d](https://github.com/zwangsaner/mmdetection3d) | [open-mmlab/mmdetection3d](https://github.com/open-mmlab/mmdetection3d) |

## 首次同步

准备好 Git 和 [Repo 启动器](https://source.android.com/docs/setup/start/requirements#install-repo)。自动配置需要 Repo 2.57 或更新版本，初始化后可用 `repo version` 查看。

```bash
mkdir openmmlab
cd openmmlab
repo init -u https://github.com/zwangsaner/openmmlab.git -b main --no-clone-bundle
repo sync
```

首次在终端同步时，Repo 会询问是否允许运行 [post-sync.py](post-sync.py)。确认信任该清单后，输入 `always` 可在这个工作区记住选择，输入 `yes` 仅允许运行一次。非交互环境可在审阅脚本后使用 `repo sync --verify`，显式允许本次运行。详见 [Repo 钩子授权说明](https://gerrit.googlesource.com/git-repo/+/HEAD/docs/repo-hooks.md#approvals)。

已有工作区直接运行一次完整的 `repo sync` 即可。Repo 会将本管理仓库检出到 `.openmmlab-hooks/`，从中加载脚本。脚本只给 `forks` 组内已检出的项目添加缺失的 `upstream`，保留自定义地址，不拉取或合并官方代码。

如果还要在工作区根目录编辑清单，把第一行换成 `git clone git@github.com:zwangsaner/openmmlab.git`。根目录的 Git 仓库管理清单、钩子和说明，各项目分别提交。

## 查看上游更新

在工作区根目录用 `-g forks` 只选中四个 fork，跳过钩子目录。

```bash
# 检查每个 fork 的官方地址
repo forall -g forks -p -c 'git remote get-url upstream'

# 拉取官方分支，查看官方 main 中尚未合入个人 fork 的提交
repo forall -g forks -c 'git fetch --no-tags upstream'
repo forall -g forks -p -c 'git log --oneline origin/main..upstream/main'
```

## 日常开发

在工作区根目录执行 `repo status` 查看改动，执行 `repo sync` 同步全部项目。只更新一个项目可以用 `repo sync mmengine`。

首次同步后项目通常处于分离 HEAD 状态。以 MMEngine 为例，先建开发分支，再在项目内提交和推送。

```bash
repo start fix-runner mmengine
cd mmengine
# 修改代码并用 git add、git commit 提交后
git push origin HEAD
```

## 添加 fork

例如，将 `open-mmlab/mmsegmentation` 以原名 fork 到 `zwangsaner` 后，在 [default.xml](default.xml) 的其他 fork 旁添加一行。

```xml
<project name="mmsegmentation" groups="forks" />
```

钩子按项目名拼出 `https://github.com/open-mmlab/mmsegmentation.git`。要跟踪其他分支，给该项目加上 `revision="refs/heads/分支名"`。同时在 `.gitignore` 中加入 `/mmsegmentation/`，避免把检出目录提交到清单仓库。

把清单提交并推送到 `main` 后，已有工作区直接运行 `repo sync` 即可。Repo 从远端更新 `.repo/manifests`，根目录中尚未推送的清单改动不会生效。
