# 文章同步清单

`articles.json` 登记哪些 Markdown 文章要自动同步到 CodeGlow 网站。合入 `main` 后，
[GitHub Actions](../.github/workflows/content-sync.yml) 会由 [scripts/sync_articles.py](../scripts/sync_articles.py)
逐篇调用网站的内容同步接口。

## 字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `sourceKey` | 是 | 文章的永久标识。小写字母、数字、连字符，以字母或数字开头，最长 128 位。**定下来就不再改**（改标题、改文件名都不影响它） |
| `sourcePath` | 是 | Markdown 文件路径，必须在 `docs/` 目录内，以 `.md` 结尾 |
| `categoryName` | 是 | 网站上的分类名，必须与后台分类名完全对应（如 `Java基础`）。分类不存在时同步会失败 |

标题、摘要、标签写在文章的 Front Matter 里，不在这个清单中：

```markdown
---
title: 文章标题
summary: 一句话摘要（不写则自动取正文第一段）
tags:
  - Java
  - Spring
---
```

## 登记示例

```json
[
  {
    "sourceKey": "java-string-builder",
    "sourcePath": "docs/01-programming-languages/java/string/string-builder/README.md",
    "categoryName": "Java基础"
  }
]
```

## 规则

- 清单里没有的文章不会被同步（不想自动发布的文章，不登记即可）。
- 首次同步在网站后台生成一篇**草稿**，需要在后台挂到思维导图节点后再手动发布。
- 之后每次同步只更新标题、正文、摘要、分类、标签；文章的发布状态、公开/私密不受影响。
- V3.0 不处理文章里的本地图片：含图片的文章先不要登记，等 V3.1。
- 清单是公开的，不要写 Token、密码或服务器凭据。

## 本地联调

```bash
CONTENT_SYNC_URL=http://127.0.0.1:8080/api/internal/content-sync/articles \
CONTENT_SYNC_TOKEN=本地的同步Token \
python3 scripts/sync_articles.py
```

只有 `127.0.0.1` / `localhost` 允许 `http://`，其它地址必须 `https://`。
