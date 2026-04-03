# 环境配置

## 安装基础依赖

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

## 准备本地配置文件

然后复制示例配置文件：

- `.env.example` -> `.env`
- `config/settings.yaml.example` -> `config/settings.yaml`
- `config/accounts.yaml.example` -> `config/accounts.yaml`
- `config/keywords.yaml.example` -> `config/keywords.yaml`

## 可选配置

- 可以设置 `CONFIG_DIR` 指向另一套配置目录，用于隔离测试环境或开发环境
