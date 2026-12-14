# Java StringBuilder 底层原理与实现

> 理解 StringBuilder 的可变字符串机制，并通过代码实验掌握字符串拼接与动态扩容的原理。

## 一、为什么需要 StringBuilder？

Java 中的 String 对象具有不可变性。

当程序需要频繁修改或拼接字符串时，可以使用 StringBuilder 减少不必要的中间字符串对象。

## 二、StringBuilder 基础使用

```java
public class StringBuilderDemo {
    public static void main(String[] args) {
        StringBuilder builder = new StringBuilder();

        builder.append("Hello");
        builder.append(" ");
        builder.append("CodeGlow");

        System.out.println(builder.toString());
    }
}
```

运行结果：

```
Hello CodeGlow
```

## 三、底层存储结构

本节结合 JDK 17 源码分析 AbstractStringBuilder 的内部存储结构。

## 四、动态扩容机制

分析容量不足时的扩容过程，并通过代码实验验证。

## 五、手动实现 MyStringBuilder

通过独立编写代码理解字符串追加、容量管理和字符访问。

## 六、时间复杂度分析

分析 append、charAt、toString 等方法的时间复杂度。

## 七、总结

总结 StringBuilder 的核心原理、适用场景以及常见错误。

## 八、参考资料

- Java 17 官方 API 文档
- OpenJDK 17 源码

微光 CodeGlow

让每一点积累，照亮前行的路。