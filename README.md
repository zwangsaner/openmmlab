# OpenMMLab

[default.xml](default.xml) 跟踪四个 fork 的 `dev` 分支。个人修改提交到 `dev`，`main` 留给官方版本。管理仓库本身使用 `main`。

运行 `repo sync` 时，[Repo](https://gerrit.googlesource.com/git-repo/) 先按清单同步 `origin/dev`，然后并行抓取各仓库的 `upstream/*`。上游抓取只更新远端跟踪引用，不合并、变基或推送代码。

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

Repo 会把管理仓库检出到 `.openmmlab-hooks/`，从中加载脚本。脚本自动补齐缺失的 `upstream`，保留已有的自定义地址。某个上游抓取失败时会显示警告，其他项目仍会继续。

新工作区首次同步后通常处于分离 HEAD 状态。要在全新检出中建立本地分支并开始开发，执行一次以下命令。

```bash
repo forall -g forks -e -c 'git branch --track main origin/main && git switch -c dev --track origin/dev'
```

如果还要在工作区根目录编辑清单，把建目录的 `mkdir openmmlab` 换成 `git clone git@github.com:zwangsaner/openmmlab.git`。根目录的 Git 仓库管理清单、钩子和说明，各项目分别提交。

## 日常开发

在 `dev` 上运行 `repo sync`。如果切到本地 `main` 查看代码，请先切回 `dev` 再同步，否则 Repo 可能会用清单指定的开发版本更新当前分支。批量执行 Git 命令时，用 `-g forks` 跳过钩子目录。

```bash
repo status
repo sync

# 查看官方 main 中个人 main 尚未包含的提交
repo forall -g forks -p -c 'git log --oneline origin/main..upstream/main'

# 查看 dev 相对官方 main 的个人提交
git -C mmengine log --oneline upstream/main..dev

# 在 mmengine 里提交修改后，推送个人开发分支
git -C mmengine push origin dev
```

钩子会处理所有已检出的 `forks` 项目，包括执行 `repo sync mmengine` 时。使用 `repo sync -l` 可离线同步，使用 `repo sync --no-verify` 可跳过本次钩子。

## 手动跟进官方 main

官方发布新提交后，确认差异，再按需从工作区根目录执行以下命令。它会将各 fork 和本地的 `main` 快进到官方 `main`，保留 `dev`。如果主分支已分叉，普通推送会拒绝覆盖，请先检查差异。

```bash
repo forall -g forks -p -v -c '
  git fetch --no-tags --refmap= upstream refs/heads/main:refs/remotes/upstream/main &&
  git push origin refs/remotes/upstream/main:refs/heads/main &&
  git fetch --no-tags origin refs/heads/main:refs/heads/main
'
```

## 添加 fork

例如，将 `open-mmlab/mmsegmentation` 以原名 fork 到 `zwangsaner` 后，先从该 fork 的主分支创建远端 `dev`，再在 [default.xml](default.xml) 的其他 fork 旁添加一行。

```xml
<project name="mmsegmentation" groups="forks" />
```

钩子按项目名拼出 `https://github.com/open-mmlab/mmsegmentation.git`。要跟踪其他分支，给该项目加上 `revision="refs/heads/分支名"`。同时在 `.gitignore` 中加入 `/mmsegmentation/`，避免把检出目录提交到清单仓库。

把清单提交并推送到 `main` 后，已有工作区直接运行 `repo sync` 即可。Repo 从远端更新 `.repo/manifests`，根目录中尚未推送的清单改动不会生效。
