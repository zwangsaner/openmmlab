# OpenMMLab

用 [Repo](https://gerrit.googlesource.com/git-repo/) 一次同步 `zwangsaner` 账号下的 OpenMMLab fork。
[default.xml](default.xml) 跟踪各仓库的 `main` 分支。每个目录都有独立的 Git 历史，`origin` 通过 HTTPS 拉取、SSH 推送。

| 本地目录 | GitHub fork |
| --- | --- |
| `mmengine/` | [zwangsaner/mmengine](https://github.com/zwangsaner/mmengine) |
| `mmcv/` | [zwangsaner/mmcv](https://github.com/zwangsaner/mmcv) |
| `mmdetection/` | [zwangsaner/mmdetection](https://github.com/zwangsaner/mmdetection) |
| `mmdetection3d/` | [zwangsaner/mmdetection3d](https://github.com/zwangsaner/mmdetection3d) |

## 首次同步

准备好 Git 和 [Repo 启动器](https://source.android.com/docs/setup/start/requirements#install-repo)，然后在新目录中执行以下命令。

```bash
mkdir openmmlab
cd openmmlab
repo init -u https://github.com/zwangsaner/openmmlab.git -b main --no-clone-bundle
repo sync
```

如果还要在工作区根目录编辑清单，把第一行换成 `git clone git@github.com:zwangsaner/openmmlab.git`。根目录的 Git 仓库只管理清单和说明，四个项目分别提交。

## 日常开发

在工作区根目录执行 `repo status` 查看改动，执行 `repo sync` 同步全部项目。只更新一个项目可以用 `repo sync mmengine`。

首次同步后项目通常处于分离 HEAD 状态。以 MMEngine 为例，先建开发分支，再在项目内提交和推送。

```bash
repo start fix-runner mmengine
cd mmengine
# 修改代码并用 git add、git commit 提交后
git push origin HEAD
```

`repo sync` 只从清单指定的 fork 拉取。要引入 `open-mmlab` 的更新，先在 GitHub 同步对应 fork，再运行 `repo sync`。

## 添加 fork

例如，将 `open-mmlab/mmsegmentation` fork 到 `zwangsaner` 后，在 [default.xml](default.xml) 的 `</manifest>` 之前添加一行。

```xml
<project name="mmsegmentation" />
```

要跟踪其他分支，给该项目加上 `revision="refs/heads/分支名"`。同时在 `.gitignore` 中加入 `/mmsegmentation/`，避免把检出目录提交到清单仓库。

把清单提交并推送到 `main` 后，已有工作区直接运行 `repo sync` 即可。Repo 从远端更新 `.repo/manifests`，根目录中尚未推送的清单改动不会生效。
