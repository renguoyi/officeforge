# OfficeForge 正式上线指南

这份指南用于网络环境不稳定时继续上线。你可以先关掉 Codex，开 VPN，按下面步骤操作。

## 方案 A：用脚本推送到 GitHub

1. 打开 PowerShell。
2. 进入项目目录：

```powershell
cd "D:\codex文件"
```

3. 开启 VPN。
4. 运行推送脚本：

```powershell
.\push-to-github-after-vpn.ps1
```

5. 如果窗口显示 GitHub 设备码：
   - 手动复制窗口里的网址到 Chrome。
   - 输入设备码。
   - 授权 Git Credential Manager。
   - 回到 PowerShell 等待 `git push` 完成。

推送完成后，仓库地址是：

```text
https://github.com/renguoyi/officeforge
```

## 方案 B：网页手动上传

如果脚本推送仍失败：

1. 解压 `D:\codex文件\officeforge-deploy.zip`。
2. 打开 GitHub 仓库：

```text
https://github.com/renguoyi/officeforge
```

3. 选择 `uploading an existing file` 或 `Add file > Upload files`。
4. 把解压后的所有文件和文件夹拖进去。
5. 提交到 `main` 分支。

注意：需要包含这些根目录文件：

- `app.py`
- `index.html`
- `requirements.txt`
- `render.yaml`
- `railway.json`
- `Procfile`
- `.env.example`
- `.gitignore`
- `.python-version`

## Render 正式部署

1. 打开 Render。
2. 选择 `New > Blueprint`。
3. 连接 GitHub 仓库 `renguoyi/officeforge`。
4. Render 会读取根目录的 `render.yaml`。
5. 在环境变量里填：

```env
OPENAI_API_KEY=你的真实 Key
```

其他变量已在 `render.yaml` 中配置：

```env
OPENAI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
OUTPUT_DIR=outputs
FLASK_ENV=production
```

6. 点击 Deploy。
7. 部署完成后打开 Render 提供的网址。
8. 测试健康检查：

```text
https://你的-render-url.onrender.com/api/health
```

看到 `status: ok` 就说明服务启动成功。

## 注意

- 不要把真实 `OPENAI_API_KEY` 上传到 GitHub。
- `outputs` 是临时输出目录，免费托管平台重启后文件可能消失，但生成后立即下载没有问题。
- 如果部署后生成失败，先看 Render 的 Logs，通常是 API Key 或模型配置问题。
