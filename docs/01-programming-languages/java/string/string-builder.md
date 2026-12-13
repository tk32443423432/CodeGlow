StringBuilder是Java的原生类API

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

charAt()方法其实是跟下标有关,遍历字符串需要索引和下标.

```java
@Override
    public char charAt(int index) {
        checkIndex(index, count);
        if (isLatin1()) {
            return (char)(value[index] & 0xff);
        }
        return StringUTF16.charAt(value, index);
    }
```

这是chatAt的源码