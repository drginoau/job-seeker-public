# Google Cloud Run 部署指南

## 1. 前置准备（一次性）

1. 注册 Google Cloud 并新建项目（例如 `job-seeker-prod`），绑定结算账号（Cloud Run 每月前 200 万次请求免费，平时基本 \$0）。
2. 本机安装 [gcloud CLI](https://cloud.google.com/sdk/docs/install) 并登录：
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
   ```

## 2. 一键部署（在项目根目录执行）

推荐区域：`australia-southeast1`（悉尼，澳洲延迟最低）或 `us-central1`。

```bash
gcloud run deploy job-seeker-api \
  --source . \
  --region australia-southeast1 \
  --allow-unauthenticated \
  --memory 1Gi \
  --timeout 120 \
  --set-env-vars '^@^JOB_SEEKER_API_KEYS={"sk-alice-001":{"owner":"Alice","expires":"2027-06-01","active":true}}'
```

> `--allow-unauthenticated` 是允许公网访问 HTTPS 入口，真正的权限由我们代码里的 `X-API-Key` 拦截校验。

部署完成后终端会打印一个 `https://job-seeker-api-xxxx.a.run.app` 网址。

## 3. 增删/停用客户激活码（不用重新打包）

```bash
gcloud run services update job-seeker-api \
  --region australia-southeast1 \
  --set-env-vars '^@^JOB_SEEKER_API_KEYS={"sk-alice-001":{"owner":"Alice","expires":"2027-06-01","active":true},"sk-bob-002":{"owner":"Bob","expires":"2027-01-01","active":false}}'
```

## 4. 发给客户

把 `Client/` 整个文件夹压缩发给客户，并告诉他把 `api_url`（上面生成的 Cloud Run 网址）和分配给他的 `api_key` 填进 `client/Config/Config.yaml` 即可。
