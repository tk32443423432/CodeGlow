---
title: Spring 事务为什么失效？
summary: 从一次真实的"半截数据"事故出发，理解 @Transactional 背后的代理机制，掌握八种失效场景的判断与修复。
tags:
  - Spring
  - 事务
  - Java
---

# Spring 事务为什么会失效？

> 理解 Spring的底层原理和事务

事务（Transactional）的作用是保证一组数据库操作**要么全部成功，要么全部失败**，从而维护数据的一致性和完整性。

具体包括四个特性（ACID）：

1. **原子性（Atomicity）**：事务中的所有操作作为一个整体，不可分割，任一操作失败则全部回滚。
2. **一致性（Consistency）**：事务执行前后，数据库始终处于合法状态，满足约束规则。
3. **隔离性（Isolation）**：多个事务并发执行时互不干扰，防止脏读、幻读等问题。
4. **持久性（Durability）**：事务一旦提交，结果永久保存，即使系统崩溃也不会丢失。

在编程中（如Spring的`@Transactional`），它用于方法或类上，让方法内的数据库操作自动纳入事务管理，异常时自动回滚，成功时自动提交，简化开发并提升可靠性。

#### 发生“半截数据”的事故：

```java
@Transactional(rollbackFor = Exception.class)  // 开启事务
    public void updatePost(Long id, PostUpdateRequest request) {
        Post post = postMapper.selectById(id);
        if (post == null) {
            throw new BusinessException(404, "文章不存在");
        }
        post.setTitle(request.title());
        post.setContent(request.content());
        post.setSummary(request.summary());
        post.setCategoryId(request.categoryId());
        post.setVisibility(request.visibility() == null ? post.getVisibility() : request.visibility());
        // status 一个字没碰——发布状态只有 publish/archive 接口能动
        postMapper.updatePost(post);
        postTagMapper.deleteByPostId(id);  // 清空旧绑定
        if (request.tags() != null) {
            for (String tagName : request.tags()) {
                Tag tag = tagService.findOrCreate(tagName);
                postTagMapper.insert(post.getId(),tag.getId());
            }
        }
        throw new RuntimeException("演示：故意失败"); 
    }
```

### 三个问题：@Transactional 到底做了什么？哪些写法让它静默失效？怎么自己验证？

**@Transactional 到底做了什么？**
setAutoCommit(false)/commit/rollback 三件套的全部工作被一个注解接管。

两个讲解点：事务的边界是整个方法（中间任何一步异常，全部回滚）；

rollbackFor 不能省——默认只回滚 RuntimeException，将来如果方法里抛的是受检异常，不写它就不回滚。

**哪些写法让它静默失效？怎么自己验证？**

#### 故意造一次失败——埋一颗“雷”

所谓造失败，就是在方法里**临时插一行 throw**。完整演示流程九步：

**第一步：埋雷。** 在 `PostService.createPost` 的最后一行 `return post.getId();` **之前**加：

```java
throw new RuntimeException("演示：故意失败");   // 临时代码，演示完删
```

**第二步：重启应用**（改了代码必重启），Apifox 登录 tk，照常创建一篇带标签的文章：

```json
{ "title": "事务演示文章", "content": "演示用", "summary": null,
  "categoryId": 2, "visibility": "PUBLIC", "tags": ["Java", "演示新标签"] }
```

**第三步：看响应。** 预期 **500**——RuntimeException 被 handler 兜底接住（控制台同时打出“未预期异常”堆栈，顺手复习兜底在干活）。

**第四步：查事故现场。** 方法明明抛异常失败了，去库里看看：

```sql
SELECT id, title, status FROM post ORDER BY id DESC LIMIT 1;      -- 文章在！
SELECT * FROM post_tag WHERE post_id = 上面查到的id;               -- 绑定也在！
SELECT * FROM tag ORDER BY id DESC LIMIT 3;                        -- "演示新标签"也被建了！
```

**结论：人已摔倒在半路，走过的脚印全留在了库里**——这就是没有事务保护的脏数据

**第五步：上药。** 给方法加注解（注意是 `org.springframework.transaction.annotation.Transactional`）：

```java
@Transactional(rollbackFor = Exception.class)
public Long createPost(PostCreateRequest request, Long authorId) { ... }
```

**第六步：重启，再创建一篇**（换个标题，比如“事务演示2”）→ 响应依然是 500。

**第七步：再查现场。** 这次 `SELECT id, title FROM post ORDER BY id DESC LIMIT 2;`——**最新一条还是上次那篇事故文章，第二次的什么都没有**：文章、新标签、绑定，全部消失了。抛异常瞬间，本方法执行过的所有 SQL 像没发生过一样。

**第八步：拆雷。** 删掉那行 throw，重启，正常创建一次 → 200 返回 id，库里有完整数据——确认药没把正常流程治坏。



### 1. 两个讲解点

**① 事务的边界 = 整个方法。** `@Transactional` 圈起来的是这个方法里的**全部**数据库操作——1 条文章 + 若干标签 + 若干绑定，从方法第一条 SQL 到最后一条，**要么全部生效，要么全部消失**，没有中间态。这就是它必须加在 **Service 方法**上的原因：一个业务动作（“发文”）恰好对应一个 Service 方法，事务保护的是业务动作的完整性；Controller 层没有 SQL，也就没有事务可言。

**② rollbackFor 为什么不能省。** Spring 的默认规则：**只有 RuntimeException 和 Error 才触发回滚**，受检异常（`IOException` 这类 extends Exception 的）默认**不回滚**——方法照常提交。这是历史设计，但对初学者是个隐蔽的坑：哪天你的方法抛了个受检异常，事务悄无声息地没生效。`rollbackFor = Exception.class` 的意思是“任何异常都给我回滚”——保险打满，一行字买个安心。

**附一个坑预警**（一句话记住就行）：`@Transactional` 生效的前提是**这个方法被“别人”调用**（Controller 调 Service ）。将来如果同类里方法 A 直接调同类的事务方法 B（`this.b()`），注解会**静默失效**——这是它最著名的坑，遇到“加了注解却没回滚”先查自调用。

### 2. 核心原理：

代理：调用方 → 代理对象（开事务 → 放行 → 正常提交/异常回滚）→ 真实对象。

“事务逻辑在代理里，this 调用绕过代理，所以注解静默失效”

同类里方法 A 无注解、内部 this.b()，b 有注解且抛异常 → 不回滚；改成注入另一个 Bean 调用 → 回滚

### 3. 常见问题与错误分析

①同类自调用 ②方法非 public: Spring Framework 6.0 起，基于类的代理默认也可以对 protected 和包可见方法应用事务。

 ③异常被 catch 吞掉: 可能就是异常被catch捕获,没有抛出

④抛受检异常没配 rollbackFor: 如果没有配置rollbackFor的话,出现异常不会发生回滚,就会继续走下去

⑤对象是 new 出来的（没被 Spring 管理）: 如果是new出来的对象,没有添加相应注解就不会被Spring管理,抛出异常Spring也不会管理

⑥引擎/连接配置 : application.yaml配置和数据库的配置问题

⑦传播行为用错 ⑧多线程跨连接

参考资料  Spring 官方文档 Transaction Management 章