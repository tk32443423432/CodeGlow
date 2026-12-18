​---
title: Java StringBuilder 底层原理与实现
summary: 理解 StringBuilder 的可变字符串机制，并通过代码实验掌握字符串拼接与动态扩容的原理。
tags:
  - Java
  - StringBuilder
​---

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

#### StringBuilder是Java的原生类API

```java
public class test13 {
    public static void main(String[] args) {
        StringBuilder stringBuilder = new StringBuilder();
        stringBuilder.append(1);
        stringBuilder.append(2);
        stringBuilder.append(3);
        stringBuilder.append(4);
        System.out.print(stringBuilder);

        System.out.println("===================分隔符===================");
        
        // 使用chatAt()方法可以遍历字符串中的元素
        for (int i = 0; i < stringBuilder.length(); i++) {
            char c = stringBuilder.charAt(i);
            System.out.println(c);
        }
    }
}
```

```java
// charAt()方法其实是跟下标有关,遍历字符串需要索引和下标.
// chatAt的源码
@Override
    public char charAt(int index) {
        checkIndex(index, count);
        if (isLatin1()) {
            return (char)(value[index] & 0xff);
        }
        return StringUTF16.charAt(value, index);
    }
```



## 三、底层存储结构

本节结合 JDK 17 源码分析 AbstractStringBuilder 的内部存储结构。

```java
abstract class AbstractStringBuilder implements Appendable, CharSequence {
    /**
     * The value is used for character storage.
     */
    byte[] value;

    /**
     * The id of the encoding used to encode the bytes in {@code value}.
     */
    byte coder;

    /**
     * The count is the number of characters used.
     */
    int count;

    private static final byte[] EMPTYVALUE = new byte[0];

    /**
     * This no-arg constructor is necessary for serialization of subclasses.
     */
    AbstractStringBuilder() {
        value = EMPTYVALUE;
    }
```

## 四、动态扩容机制

**StringBuilder**本质上就是一个**可以动态扩容的字符数组。**

只有当数组容量不足的时候,才会进行扩容,扩容的整个过程是这样的:

![image-20261216133447621](assets/image-20261216133447621.png)

## 五、手动实现 MyStringBuilder

通过独立编写代码理解字符串追加、容量管理和字符访问。

```java
package StringBuilderTest;

public class MyStringBuilder {

    public static void main(String[] args) {
        // 创建一个容量为6的字符数组
        MyStringBuilder sb = new MyStringBuilder(6);
        sb.append("Java");
        String s1 = sb.toString();  // toString 做转换
        sb.append(" SE");

        System.out.println(s1);
        System.out.println(sb);  // sb.append追加了 SE

    }
    private char[] value;  // 负责存储实际的字符

    private int size;  // 负责记录已经保存了多少个有效字符。

    // 在当前对象构造过程中调用本类的另一个构造方法。
    public MyStringBuilder() {
        this(16);
    }

    public MyStringBuilder(int capacity) {

        if (capacity < 0) {
            throw new NegativeArraySizeException("容量不能为负数");
        }
        value = new char[capacity];
        size = 0;
    }

    public MyStringBuilder append(char c) {
        ensureCapacity(size + 1);
        value[size] = c;
        size++;
        return this;
    }

    public MyStringBuilder append(String string) {
        if (string == null) {
            string = "null";
        }

        for (int i = 0; i < string.length(); i++) {
            append(string.charAt(i));
        }
        return this;
    }

    // 实现 ensureCapacity 动态扩容
    private void ensureCapacity(int minCapacity) {
        // 1.判断是否需要扩容
        if (minCapacity <= value.length) return;

        // 2.计算新的容量
        int newCapacity = value.length * 2 + 2;
        if (newCapacity < minCapacity) {
            newCapacity = minCapacity;
        }

        // 3.创建数组并复制数据
        char[] newValue = new char[newCapacity];
        for (int i = 0; i < size; i++) {
            newValue[i] = value[i];
        }
        // 4.替换数组引用
        value = newValue;
    }

    public int length() {
        return size;
    }

    public int capacity() {
        return value.length;
    }

    public char charAt(int index) {
        if (index < 0 || index >= size) {
            throw new StringIndexOutOfBoundsException(index);
        }
        return value[size];
    }

    @Override
    public String toString() {
        return new String(value , 0,size);
    }
}
```

## 六、时间复杂度分析

分析 append、charAt、toString 等方法的时间复杂度。

Append(char)是单字符追加,一个一个字符的追加和拼接,时间复杂度为O(1)

Append(String)同样也是如此,不过Append(String)会使用for循环在遍历数组和调用append(char)来进行追加字符,只有当数组内部空间不足的时候才会进行扩容,但是扩容的时间复杂度又需要另外分析

toString()方法的时间复杂度为O(N),因为它涉及到字符串的创建,所以是O(N)

## 七、总结

总结 StringBuilder 的核心原理、适用场景以及常见错误。

核心原理就是通过append()追加字符,当数组空间不足的时候会调用ensureCapacity()进行动态扩容,然后需要将旧数组的元素复制到新创建的数组当中,同时把value = newValue引用指向新数组。

## 八、参考资料

- Java 17 官方 API 文档
- OpenJDK 17 源码

微光 CodeGlow

让每一点积累，照亮前行的路。