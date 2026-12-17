# 2026-12-12 第 6 周第 4 天：对象内存布局、EXPLAIN 执行计划、provide 与 inject、进程信号

今天是 **12 月 12 日，第 6 周第 4 天**。从 11 月 4 日开始的四周冲刺已经在 12 月 1 日收束，之后改为综合错题与高频题轮换：从 Java、JVM、MySQL、Redis、Spring、Vue、Linux、Docker 这些已经铺过的方向里，抽出还没有单独讲透、但面试里很常见的题，并避开最近两天刚讲过的原题。前两天的题目是：12 月 10 日的 `Integer` 缓存与自动装箱、`ORDER BY` 与 `filesort`、Vue Router 的 hash 与 history 模式、软链接与硬链接；12 月 11 日的 `CopyOnWriteArrayList` 写时复制、Redis ZSet 与跳表、`COUNT(*)` / `COUNT(1)` / `COUNT(列)`、Spring 事务回滚规则。今天四道题换成：

1. **JVM：一个 Java 对象在内存里长什么样？对象头里存了什么？为什么一个只放了一个 `int` 的对象，占用的空间不止 4 个字节？** 第 1 周讲过堆、栈、元空间分别放什么，第 5 周讲过引用类型和 G1。今天往里再走一层：单个对象内部由哪几部分组成，以及这和锁、垃圾回收的「对象年龄」有什么关系。
2. **MySQL：`EXPLAIN` 是做什么的？结果里的 `type`、`key`、`rows`、`Extra` 分别怎么看？** 第 2 周讲慢 SQL 排查时用到过 `EXPLAIN`，之后索引下推、`ORDER BY` 也提到过它输出的个别字样。今天把这张结果表整体讲一遍：每一列是什么意思，按什么顺序读。
3. **Vue3：`provide` 和 `inject` 是什么？祖先组件怎样把数据直接交给很深的后代组件？和 `props`、Pinia 怎么选？** 第 2 周讲组件通信时以 `props` 和事件为主，第 3 周讲过 Pinia。今天补上「跨越多层传递」这一种方式，以及它容易踩的响应式和修改来源问题。
4. **Linux：`kill` 到底做了什么？`SIGTERM`、`SIGINT`、`SIGKILL` 有什么区别？为什么 `kill -9` 之后程序没有机会做收尾？** 第 3 周讲 systemd、第 4 周讲 `docker stop` 优雅停机时都碰到过停止信号，但没有单独讲「信号」本身。今天从信号是什么讲起，再说退出码 143、137 是怎么来的。

以下案例都是**教学示例**，用来理解问题，不是核实过的事故，也不要直接当作自己的项目经历。

### 1. JVM：一个 Java 对象在内存里长什么样？对象头（Mark Word、类型指针）里存了什么？为什么一个只放了一个 `int` 字段的对象，占用的空间不止 4 个字节？

**这是什么**

先把会用到的词对齐。用户目前在补 JVM 基础，所以从最基本的地方说起。

- **JVM**（Java 虚拟机）：运行 Java 程序的程序。我们写的 `.java` 文件会先被编译成 `.class` 字节码，再交给 JVM 执行。内存怎么分配、垃圾怎么回收，主要由 JVM 负责。
- **对象**（object）：用 `new` 创建出来的一个具体实例。比如 `new User()` 就在内存里造出了一个 `User` 对象。
- **字段**（field）：对象里保存的数据，比如 `User` 里的 `int age`、`String name`。
- **堆**（heap）：JVM 内存中专门用来存放对象的一大块区域。绝大多数 `new` 出来的对象都放在堆里。
- **引用**（reference）：指向某个对象的「地址信息」。变量 `User u = new User();` 里，`u` 本身不是对象，而是一个指向堆中对象的引用。
- **字节**（byte）：内存大小的基本单位。一个 `int` 占 4 字节，一个 `long` 占 8 字节。

一个对象在堆里占用的空间，不只是它的字段加起来那么多。它通常由三部分组成：

1. **对象头**（object header）：放在对象最前面的一段管理信息。它又分成两块：
   - **Mark Word**（标记字）：记录这个对象自身的运行状态，比如它的哈希码、垃圾回收时用到的「年龄」、它当前的锁状态。
   - **类型指针**（klass pointer）：指向「这个对象属于哪个类」的信息。JVM 靠它知道这个对象是 `User` 还是 `Order`。
2. **实例数据**（instance data）：对象自己的字段，比如 `age` 的值。
3. **对齐填充**（padding）：为了让对象的总大小满足对齐要求，在末尾补上的空字节。

**为什么需要对象头**

对象除了保存业务数据，JVM 还要管理它：

- 垃圾回收（GC，Garbage Collection，自动找出不再使用的对象并释放它们占用的内存）需要知道对象被回收流程处理过几轮，这就是「年龄」。
- `synchronized` 加锁时，需要在对象上记录锁的状态。
- 调用 `hashCode()`、判断对象类型、做类型转换时，需要知道对象属于哪个类。

这些信息必须跟着对象一起保存，所以每个对象前面都有对象头。它不存业务数据，但对 JVM 管理对象是必需的。

**简明回答**

在常见的 64 位 HotSpot 虚拟机（Oracle 和 OpenJDK 默认使用的 JVM 实现）上，并且开启了「压缩指针」时：

- Mark Word 占 **8 字节**。
- 类型指针占 **4 字节**（开启压缩类型指针时；不压缩时是 8 字节）。
- 所以普通对象的对象头一般是 **12 字节**。
- 数组对象的对象头后面还多一个 **4 字节的数组长度**，所以数组头一般是 16 字节。
- 对象总大小默认按 **8 字节对齐**：总大小不是 8 的倍数时，末尾补齐。

因此，一个没有任何字段的对象，大小是 12 字节对象头加 4 字节填充，共 **16 字节**。一个只有一个 `int` 字段的对象，是 12 字节对象头加 4 字节的 `int`，正好 16 字节，而不是 4 字节。

「压缩指针」（compressed oops，oops 指 ordinary object pointer，普通对象指针）是一种节省内存的做法：在堆不太大时（通常小于约 32GB），JVM 用 32 位来表示引用和类型指针，而不是 64 位，这样每个引用从 8 字节变成 4 字节。它默认开启，但具体大小会受 JVM 参数和堆大小影响，所以面试时说「常见情况下」更稳妥。

**延伸：用工具看一次真实的对象布局**

下面是在本机 OpenJDK 21 上，用 JOL（Java Object Layout，一个专门查看对象内存布局的工具）打印的结果。

输入：几个不同的类，分别创建对象，打印它们内部各部分的偏移和大小。

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.vm.VM;

public class LayoutDemo {
    static class Empty {}                                   // 没有任何字段
    static class OneInt { int a; }                          // 只有一个 int
    static class Mixed { boolean flag; long big; int n; byte b; } // 多个不同类型的字段

    public static void main(String[] args) {
        System.out.println(VM.current().details());
        System.out.println(ClassLayout.parseClass(Empty.class).toPrintable());
        System.out.println(ClassLayout.parseClass(OneInt.class).toPrintable());
        System.out.println(ClassLayout.parseClass(Mixed.class).toPrintable());
        System.out.println(ClassLayout.parseInstance(new int[3]).toPrintable());
    }
}
```

本机实际输出（节选，保留关键部分）：

```text
# VM mode: 64 bits
# Compressed references (oops): 3-bit shift
# Object alignment: 8 bytes
# Field sizes:  ref 4, bool 1, byte 1, char 2, short 2, int 4, float 4, long 8, double 8

LayoutDemo$Empty object internals:
OFF  SZ   TYPE DESCRIPTION               VALUE
  0   8        (object header: mark)     N/A
  8   4        (object header: class)    N/A
 12   4        (object alignment gap)    
Instance size: 16 bytes

LayoutDemo$OneInt object internals:
OFF  SZ   TYPE DESCRIPTION               VALUE
  0   8        (object header: mark)     N/A
  8   4        (object header: class)    N/A
 12   4    int OneInt.a                  N/A
Instance size: 16 bytes

LayoutDemo$Mixed object internals:
OFF  SZ      TYPE DESCRIPTION               VALUE
  0   8           (object header: mark)     N/A
  8   4           (object header: class)    N/A
 12   4       int Mixed.n                   N/A
 16   8      long Mixed.big                 N/A
 24   1   boolean Mixed.flag                N/A
 25   1      byte Mixed.b                   N/A
 26   6           (object alignment gap)    
Instance size: 32 bytes

[I object internals:
OFF  SZ   TYPE DESCRIPTION               VALUE
  0   8        (object header: mark)     0x0000000000000001 (non-biasable; age: 0)
  8   4        (object header: class)    0x00002708
 12   4        (array length)            3
 16  12    int [I.<elements>             N/A
 28   4        (object alignment gap)    
Instance size: 32 bytes
```

怎么读这张表：

- `OFF` 是这一部分从对象开头算起的偏移（第几个字节开始），`SZ` 是它占多少字节。
- `object header: mark` 就是 Mark Word，8 字节；`object header: class` 就是类型指针，这里是 4 字节。
- `Empty`：12 字节对象头，再补 4 字节对齐，共 16 字节。
- `OneInt`：12 字节对象头加 4 字节 `int`，正好 16 字节，不需要填充。
- `Mixed`：字段在内存里的顺序**不一定等于代码里声明的顺序**。这里 JVM 把 4 字节的 `int n` 放在前面，紧跟对象头；然后是 8 字节的 `long big`；最后是 1 字节的 `boolean` 和 1 字节的 `byte`。字段一共 4 + 8 + 1 + 1 = 14 字节，加上 12 字节对象头是 26 字节，补 6 字节对齐到 32 字节。
- `int[3]`：数组多了 4 字节的长度（值为 3），3 个 `int` 共 12 字节，合计 8 + 4 + 4 + 12 = 28 字节，补 4 字节到 32 字节。

**延伸：Mark Word 里的内容会变**

Mark Word 不是固定不变的。它会根据对象当前的状态，存放不同的信息。下面演示「哈希码」什么时候写进去。

```java
Object o = new Object();
System.out.println("before hashCode:");
System.out.println(ClassLayout.parseInstance(o).toPrintable());
int h = o.hashCode();   // 第一次获取这个对象的身份哈希码
System.out.println("after hashCode, identity hash = " + h + " (hex " + Integer.toHexString(h) + ")");
System.out.println(ClassLayout.parseInstance(o).toPrintable());
```

本机实际输出：

```text
before hashCode:
OFF  SZ   TYPE DESCRIPTION               VALUE
  0   8        (object header: mark)     0x0000000000000001 (non-biasable; age: 0)
  8   4        (object header: class)    0x00000e90
 12   4        (object alignment gap)    
Instance size: 16 bytes

after hashCode, identity hash = 2101440631 (hex 7d417077)
OFF  SZ   TYPE DESCRIPTION               VALUE
  0   8        (object header: mark)     0x0000007d41707701 (hash: 0x7d417077; age: 0)
  8   4        (object header: class)    0x00000e90
 12   4        (object alignment gap)    
Instance size: 16 bytes
```

执行顺序说明：

1. 刚创建的 `Object`，Mark Word 是 `0x...01`，里面还没有哈希码，年龄是 0。
2. 调用 `o.hashCode()`。`Object` 默认的 `hashCode` 返回的是「身份哈希码」（identity hash code），它和对象的身份相关，不是根据字段内容算出来的。
3. 这次调用之后，哈希码 `7d417077` 被写进了 Mark Word。以后再调用 `hashCode()`，直接从这里取，结果不变。

Mark Word 里常见的信息包括：

- **身份哈希码**：如上所述，第一次需要时才计算并保存。
- **GC 年龄**（age）：对象每熬过一次年轻代垃圾回收，年龄通常加一。年龄到一定程度，对象可能被晋升到老年代。第 1 周讲堆分代时说过：年轻代放新创建的对象，老年代放存活较久的对象。
- **锁状态**：对象是否被加锁、是哪种锁。第 5 周第 3 天讲 `synchronized` 锁升级时提到过，锁信息与对象头有关。

边界：Mark Word 的具体位布局在不同 JDK 版本之间有调整。比如偏向锁在较新的 JDK 中默认关闭并已被移除，上面输出里的 `non-biasable` 就表示这个对象不参与偏向锁。面试时讲清「它保存哈希码、GC 年龄、锁状态」即可，不必背死每一位。

**延伸：对比与边界**

1. **对象大小不等于「字段大小之和」**：还要加上对象头和对齐填充。估算内存时漏掉对象头，会明显低估。
2. **引用字段本身也占空间**：开启压缩指针时，一个引用字段占 4 字节。但它指向的那个对象是另一块内存，不包含在当前对象的大小里。比如 `User` 里有一个 `String name`，`User` 对象里只放了 4 字节的引用，字符串对象本身在堆的别处。JOL 里 `ClassLayout` 统计的是对象自身的大小；要统计连同引用对象在内的总大小，可以用 JOL 的 `GraphLayout`。
3. **基本类型和包装类型不同**：`int` 字段直接占 4 字节；`Integer` 字段是一个引用，指向一个 `Integer` 对象，那个对象自己也有对象头。所以大量使用包装类型会比基本类型占更多内存。
4. **对齐不是浪费，是为了访问效率**：CPU 按一定边界读取内存更高效，JVM 默认把对象按 8 字节对齐。
5. **不要把对象布局和栈混在一起**：对象在堆里；方法执行时的局部变量、调用信息在栈（每个线程一块，保存方法调用过程的内存区域）里。局部变量如果是引用，栈里保存的是引用，对象本身仍在堆里。

**教学示例：一次导入任务把几十万个小对象放进列表，堆占用远超按字段估算的大小**

一个教学示例是：一个批量导入功能，读取文件后把每一行转成一个小对象，放进 `List`，全部读完后再统一处理。每个对象只有两个 `int` 字段和一个 `boolean` 字段。开发时按「每个对象大约 9 字节」估算，认为 100 万行也就十几 MB。实际运行时，堆占用明显更大，数据量再涨一些就出现内存紧张。

按顺序分析：

1. 先看单个对象的构成。两个 `int` 加一个 `boolean` 是 4 + 4 + 1 = 9 字节，但前面还有 12 字节对象头，合计 21 字节，再对齐到 24 字节。
2. 再看列表本身。`ArrayList` 内部是一个引用数组，每个元素是一个 4 字节的引用，指向对应的对象。这一部分之前也没有算进去。
3. 如果某些字段用的是 `Integer`、`Boolean` 这类包装类型，每个包装对象又各自有对象头，占用还会继续增加。
4. 还要考虑读取过程中产生的临时对象，比如按行切分出来的字符串，它们在被回收之前也占着堆。
5. 处理方式：用 JOL 或堆转储（heap dump，把某一时刻堆里的对象情况保存成文件）确认实际占用；把「全部读进内存再处理」改成「分批读取、分批处理」，每批处理完就让这批对象可以被回收；能用基本类型的字段不用包装类型。

这个示例说明：估算内存时，要按「对象头 + 字段 + 对齐 + 引用」来算，并且考虑同时存活的临时对象。

**两年经验口径**

> 在常见的 64 位 HotSpot 虚拟机、开启压缩指针的情况下，一个普通 Java 对象由对象头、实例数据和对齐填充组成。对象头包括 8 字节的 Mark Word 和 4 字节的类型指针。Mark Word 里会保存身份哈希码、GC 年龄和锁状态，这些内容会随对象状态变化；类型指针指向对象所属的类。数组对象还多 4 字节的数组长度。对象总大小默认按 8 字节对齐，所以没有字段的对象通常是 16 字节，只有一个 `int` 字段的对象也是 16 字节。字段在内存中的排列顺序不一定和声明顺序一致。引用字段本身只占 4 字节，它指向的对象另外计算。估算内存时要把对象头、对齐和包装类型的额外对象都考虑进去，具体大小可以用 JOL 这类工具查看，也会受 JVM 版本和参数影响。


### 2. MySQL：`EXPLAIN` 是做什么的？结果里的 `type`、`key`、`rows`、`Extra` 分别怎么看？`type` 从好到差大致怎么排？`Using filesort`、`Using temporary`、`Using index` 各说明什么？

**这是什么**

先把词对齐。

- **SQL**：操作关系型数据库的语言。比如 `SELECT * FROM orders WHERE user_id = 10` 表示「从订单表里找出用户编号等于 10 的订单」。
- **索引**（index）：数据库为了加快查找而额外维护的一种有序数据结构。第 1 周讲过，InnoDB（MySQL 默认的存储引擎，也就是真正负责存数据和查数据的那一层）的索引用 B+ 树组织。有合适的索引时，数据库可以像查字典目录一样快速定位；没有合适的索引时，可能只能一行一行地检查整张表。
- **执行计划**（execution plan）：MySQL 在真正执行一条 SQL 之前，先决定「怎么查」：用哪个索引、按什么顺序读表、要不要排序。这份决定就是执行计划。
- **优化器**（optimizer）：MySQL 里负责挑选执行计划的组件。同一条 SQL 可能有多种执行方式，优化器会根据统计信息估算每种方式的代价，选它认为代价较低的一种。

`EXPLAIN` 是 MySQL 提供的一条命令：在 `SELECT`、`UPDATE`、`DELETE` 等语句前面加上 `EXPLAIN`，MySQL **不会真正执行并返回数据**（普通 `EXPLAIN` 的情况下），而是把优化器选出来的执行计划列成一张表给你看。

**为什么需要它**

一条 SQL 慢，原因可能是没用上索引、用错了索引、扫描的行数太多、需要额外排序或建临时表。只看 SQL 本身，很难判断 MySQL 实际打算怎么执行。`EXPLAIN` 把这个决定展示出来，让人能看到问题出在哪一步。

**简明回答**

用法是在语句前加 `EXPLAIN`：

```sql
EXPLAIN SELECT id, status FROM orders WHERE user_id = 10 ORDER BY created_at DESC;
```

结果中每一行通常对应执行计划里的一张表或一个步骤。常见列的含义：

- **`id`**：查询中每个 `SELECT` 的编号。编号相同的行属于同一步骤；编号不同，通常表示有子查询或 `UNION`（把多个查询结果合并）。
- **`select_type`**：这一行是什么类型的查询，比如 `SIMPLE`（简单查询，没有子查询和 `UNION`）、`PRIMARY`（最外层查询）、`SUBQUERY`（子查询）、`DERIVED`（派生表，也就是 `FROM` 后面括号里的子查询）。
- **`table`**：这一行访问的是哪张表。
- **`type`**：访问这张表的方式，也叫访问类型。它反映了大概要读多少数据，是判断效率时最先看的列之一。
- **`possible_keys`**：优化器认为**可能**用得上的索引。
- **`key`**：优化器**实际选用**的索引。如果是 `NULL`，表示这一步没有使用索引。
- **`key_len`**：实际使用的索引长度，可以用来判断联合索引里有几个列被用上了。
- **`ref`**：和索引比较的是什么，比如常量、另一个表的某一列。
- **`rows`**：优化器**估计**这一步需要读取的行数。它是估算值，不是实际值。
- **`filtered`**：估计经过条件过滤后，剩下的行占读取行数的百分比。
- **`Extra`**：额外信息，比如是否需要排序、是否用了临时表、是否只读索引就能得到结果。

**延伸：`type` 从好到差大致怎么排**

下面按常见的从好到差排列。实际判断还要结合扫描行数和业务数据量，不能只凭一个等级下结论。

1. **`system` / `const`**：表最多只有一行，或者通过主键、唯一索引和一个常量比较，最多找到一行。比如 `WHERE id = 5`，`id` 是主键。
2. **`eq_ref`**：多表连接时，对被连接的表，前面每一行都能通过主键或唯一索引**恰好匹配一行**。
3. **`ref`**：通过普通索引（非唯一）查找，可能匹配多行。比如在 `user_id` 上有普通索引，查询 `WHERE user_id = 10`。
4. **`range`**：只读取索引中的一个范围。比如 `WHERE created_at >= '2026-12-01'`、`IN (...)`、`BETWEEN`。
5. **`index`**：扫描整个索引。它读的是索引，不一定读整行数据，但如果索引很大，代价也不小。
6. **`ALL`**：全表扫描，一行一行地读整张表。表很小时问题不大，表很大时通常要重点关注。

有一个容易混淆的点：`type` 列里的 `index` 表示「扫描整个索引」；而 `Extra` 列里的 `Using index` 表示「覆盖索引」，两者不是一回事。

**延伸：`Extra` 里常见的字样**

- **`Using index`**：覆盖索引。查询需要的列都能从索引里直接拿到，不需要再回到表中读取完整的行（也就是不需要「回表」，第 1 周讲过）。
- **`Using index condition`**：索引下推。存储引擎在索引上就先过滤一部分条件，减少回表次数。第 6 周第 1 天讲过。
- **`Using where`**：在存储引擎取出数据之后，MySQL 服务层还要用 `WHERE` 条件再过滤。它本身不一定说明有问题，要结合 `type` 和 `rows` 看。
- **`Using filesort`**：不能直接按索引的顺序得到所需的排序结果，需要额外排序。名字里有 file，但排序不一定发生在磁盘文件上，数据量小时可以在内存里完成。第 6 周第 2 天讲过。
- **`Using temporary`**：执行过程中需要建立临时表，常见于某些 `GROUP BY`、`DISTINCT`、`UNION` 或排序场景。
- **`Using join buffer`**：连接时没能用上被连接表的索引，需要借助连接缓冲区。

**延伸：按什么顺序读一张 `EXPLAIN` 结果**

1. 先看 `id` 和 `select_type`，弄清有几个步骤、有没有子查询。
2. 看 `table`，知道每一行对应哪张表。
3. 看 `type`，判断访问方式是精确定位、范围读取，还是全表扫描。
4. 看 `key` 和 `key_len`，确认实际用了哪个索引、联合索引用上了几列。`possible_keys` 里有索引，不代表 `key` 一定选了它。
5. 看 `rows` 和 `filtered`，估计要处理多少数据。
6. 看 `Extra`，检查是否有额外排序、临时表，或者是否用上了覆盖索引。

**延伸：边界**

1. **`rows` 是估算值**：优化器根据统计信息估算，统计信息不准确时，估算值和实际值可能差很多。要看实际执行情况，可以用 `EXPLAIN ANALYZE`（MySQL 8.0.18 起提供）。它会**真正执行**这条语句，并给出实际耗时和实际行数。对 `SELECT` 来说它只是读取；如果拿它分析 `UPDATE`、`DELETE`，要注意它会真正修改数据，只适合在测试环境使用。
2. **用了索引不等于快**：`key` 不为空，只说明用了索引。如果索引筛选出来的范围很大，或者要大量回表，仍然可能慢。
3. **全表扫描不等于一定要优化**：小表全表扫描可能比走索引更快，优化器有时会主动选择全表扫描。
4. **执行计划会变**：数据量变化、统计信息更新、MySQL 版本不同，都可能让优化器选出不同的计划。
5. **普通 `EXPLAIN` 不执行查询**：所以它显示的是优化器的计划，不包含真实运行时间。

**教学示例：订单列表按用户查询并按时间倒序，页面越来越慢**

一个教学示例是：后台订单列表页，按 `user_id` 查询某个用户的订单，并按 `created_at` 倒序分页。表里订单越来越多后，这个页面明显变慢。

排查时按顺序做：

1. 先从慢查询日志里找到这条 SQL，确认是哪条语句慢。
2. 对这条 SQL 执行 `EXPLAIN`。假设看到：`type` 是 `ref`，`key` 是 `user_id` 上的普通索引，`rows` 比较大，`Extra` 里有 `Using filesort`。这组结果是为了说明读法而假设的，不是某次真实查询的输出。
3. 解读：查询确实通过 `user_id` 索引找到了这个用户的订单，所以不是全表扫描；但排序字段 `created_at` 不在这个索引的后续顺序里，所以需要把找到的订单额外排序，出现 `Using filesort`。如果这个用户的订单很多，排序的代价就会变明显。
4. 考虑建一个联合索引 `(user_id, created_at)`。这样同一个用户的订单在索引里已经按时间排好，查询可以按索引顺序读取，有机会避免额外排序。
5. 再建索引后重新 `EXPLAIN`，看 `key` 是否变成新索引、`Extra` 里的 `Using filesort` 是否消失。必要时用 `EXPLAIN ANALYZE` 对比实际耗时。
6. 同时检查是否有深分页问题。第 3 周讲过，页码很靠后时，即使有索引，也可能因为要跳过大量行而变慢。

这个示例的重点不是「看到 `Using filesort` 就一定要加索引」，而是先用 `EXPLAIN` 看清查询走了哪一步，再决定是否调整索引，并在调整后复查。

**两年经验口径**

> `EXPLAIN` 用来查看优化器为一条 SQL 选择的执行计划。我会先看 `type`，判断是 `const`、`ref`、`range` 这类定位或范围读取，还是 `index`、`ALL` 这类大范围扫描；再看 `key` 确认实际用了哪个索引，看 `key_len` 判断联合索引用上了几列；然后看 `rows` 估计扫描量，看 `Extra` 里有没有 `Using filesort`、`Using temporary`，或者是否出现表示覆盖索引的 `Using index`。要注意 `rows` 是估算值，想看实际执行的行数和耗时可以用 `EXPLAIN ANALYZE`，但它会真正执行语句。用了索引不一定快，小表全表扫描也不一定慢，要结合数据量和实际耗时判断。优化之后要再跑一次 `EXPLAIN` 复查。


### 3. Vue3：`provide` 和 `inject` 是什么？祖先组件怎样把数据直接交给很深的后代组件？为什么注入到的数据有时不更新？它和 `props`、Pinia 怎么选？

**这是什么**

先把词对齐。

- **组件**（component）：Vue 页面由一块一块可复用的部分组成，每一块就是一个组件，比如导航栏、表格、按钮。
- **父组件、子组件、祖先组件、后代组件**：组件可以嵌套。直接包着某个组件的是它的父组件；隔了好几层、在更外面包着它的是祖先组件；反过来，被包在里面的是后代组件。
- **`props`**：父组件向子组件传数据的方式。父组件在使用子组件时写上属性，子组件通过 `props` 接收。
- **响应式**（reactive）：数据变化后，用到这份数据的页面会自动更新。`ref` 和 `reactive` 是 Vue3 创建响应式数据的两种方式。

`provide`（提供）和 `inject`（注入）是 Vue 提供的一组 API（程序接口）：

- 祖先组件调用 `provide(键, 值)`，把一份数据「提供」出去。
- 它的任意后代组件调用 `inject(键)`，按同一个键把这份数据「取」出来。
- 中间隔了多少层组件都可以，中间的组件不需要帮忙转发。

**为什么需要它**

用 `props` 传数据时，只能从父组件传给直接子组件。如果数据在最外层，而使用它的组件在第 5 层，就要一层一层往下传：第 1 层传给第 2 层，第 2 层再传给第 3 层，一直传到第 5 层。中间那些组件自己根本不用这份数据，却都要声明并转发一次。这种情况常被称为「逐层透传」（prop drilling）。

`provide` / `inject` 让祖先直接把数据交给需要它的后代，中间层不用参与。常见用途有：主题、语言、当前登录用户信息、表单整体配置，以及组件库内部「父组件和子组件之间的约定」，比如一组标签页组件把当前选中项提供给每个标签。

**简明回答**

- 在祖先组件的 `setup` 中调用 `provide('theme', theme)`。
- 在后代组件的 `setup` 中调用 `const theme = inject('theme')`。
- 如果没有任何祖先提供这个键，`inject` 返回 `undefined`。可以给第二个参数作为默认值：`inject('theme', 'light')`。
- 如果提供的是响应式数据（比如 `ref`），后代注入到的也是这份响应式数据，祖先修改后，后代会跟着更新。
- 如果提供的是普通值（比如普通字符串），它不是响应式的，之后即使祖先变量变了，后代也不会因此更新。

**延伸：用一个小程序看跨层取值、默认值和「就近覆盖」**

下面在本机用 Vue 3.5 的服务端渲染（在 Node.js 里把组件渲染成 HTML 字符串，不需要浏览器）运行。

输入：三层组件。最外层 `GrandParent` 提供 `theme`；中间层 `Middle` 什么都不传；最里层 `Child` 注入 `theme`，并注入一个没有人提供的 `notProvided`。

```js
import { createSSRApp, h, provide, inject, ref, readonly, isRef, defineComponent } from 'vue';
import { renderToString } from '@vue/server-renderer';

const show = (v) => isRef(v) ? v.value : v;   // 如果取到的是 ref，就显示它里面的值

const GrandParent = defineComponent({
  setup(_, { slots }) {
    const theme = ref('light');
    provide('theme', readonly(theme));          // 提供只读版本，后代不能直接改
    provide('setTheme', (v) => { theme.value = v; }); // 同时提供一个修改方法
    return () => h('div', slots.default());
  }
});
const Middle = defineComponent({
  setup(_, { slots }) { return () => h('section', slots.default()); }
});
const Child = defineComponent({
  setup() {
    const theme = inject('theme', 'default-theme');
    const missing = inject('notProvided', 'fallback');
    return () => h('p', 'theme=' + show(theme) + ', missing=' + missing);
  }
});
// 中间层自己也 provide 了同名的 theme
const MiddleOverride = defineComponent({
  setup(_, { slots }) { provide('theme', ref('middle-dark')); return () => h('section', slots.default()); }
});

const tree = (Mid) => createSSRApp({ render: () => h(GrandParent, null,
  { default: () => h(Mid, null, { default: () => h(Child) }) }) });
console.log('1 跨过中间层取到祖先的值:', await renderToString(tree(Middle)));
console.log('2 没有祖先提供时用默认值:', await renderToString(createSSRApp({ render: () => h(Child) })));
console.log('3 中间层提供同名值时取最近的:', await renderToString(tree(MiddleOverride)));
```

执行顺序说明：

1. 第 1 种情况：`GrandParent` 先执行 `setup`，提供 `theme`；然后渲染 `Middle`，它只是把内容包起来；最后渲染 `Child`，`Child` 沿着组件层级向上找，找到 `GrandParent` 提供的 `theme`，值为 `light`。`notProvided` 没有人提供，所以用默认值 `fallback`。
2. 第 2 种情况：只有 `Child`，没有任何祖先提供 `theme`，所以用默认值 `default-theme`。
3. 第 3 种情况：中间层 `MiddleOverride` 也提供了同名的 `theme`。`inject` 取的是**离自己最近的那个祖先**提供的值，所以结果是 `middle-dark`，而不是最外层的 `light`。

本机实际输出：

```text
1 跨过中间层取到祖先的值: <div><section><p>theme=light, missing=fallback</p></section></div>
2 没有祖先提供时用默认值: <p>theme=default-theme, missing=fallback</p>
3 中间层提供同名值时取最近的: <div><section><p>theme=middle-dark, missing=fallback</p></section></div>
```

**延伸：响应式怎么保持**

1. **提供 `ref` 或 `reactive` 对象**：后代拿到的是同一个响应式对象，祖先修改后，后代模板里用到它的地方会更新。
2. **提供普通值**：比如 `provide('count', 1)`，这只是当时的一个普通数字，不是响应式的。
3. **提供 `ref` 的 `.value`**：比如 `const count = ref(1); provide('count', count.value)`。这里传出去的是数字 1 本身，响应式联系被断开了。之后 `count.value` 变成 2，后代拿到的仍然是 1。如果希望后代跟着变，应该直接提供 `count` 这个 `ref`。
4. **需要后代也能触发修改时**：推荐由提供方同时提供一个修改方法，比如上面的 `setTheme`。这样数据的修改仍然集中在提供方，便于追踪是谁改的。也可以用 `readonly` 包一层再提供，防止后代直接修改。

**延伸：和 `props`、Pinia 对比**

- **`props` / 事件**：父子之间一层一层传递。关系清楚，数据从哪来、到哪去一眼能看出来。适合父子直接通信，或者层级不深的情况。
- **`provide` / `inject`**：祖先和后代跨层传递，中间层不需要转发。适合某个组件树内部共享的数据，比如主题、表单配置、组件库内部协作。缺点是数据来源不如 `props` 直观，层级深时不容易看出是哪个祖先提供的。
- **Pinia**：全局状态管理库。第 3 周讲过，它适合多个页面、多个不相关组件都要用的状态，比如登录用户、权限列表、购物车。它有明确的 store、调试工具支持，状态来源更集中。

选择时可以这样想：父子之间传，用 `props`；某个局部组件树里跨多层传，用 `provide` / `inject`；跨页面、全局共享，用 Pinia。

**延伸：边界**

1. **`inject` 只能拿到祖先提供的数据**：兄弟组件、子组件提供的数据，拿不到。
2. **同名键会被更近的祖先覆盖**：如上面第 3 种情况。
3. **键可以用字符串，也可以用 `Symbol`**（一种唯一值类型）。大型项目或组件库里用 `Symbol` 作键，可以避免不同地方碰巧用了相同的字符串键而互相覆盖。
4. **在 `setup` 之外调用要小心**：`inject` 默认要在 `setup` 或 `<script setup>` 中同步调用，因为它需要知道当前是哪个组件。
5. **不要把它当成所有数据的通道**：如果很多组件都通过注入读写同一份数据，又没有统一的修改方法，出问题时很难查到是谁改的。

**教学示例：后台布局切换主题后，深层的表格按钮颜色没有跟着变**

一个教学示例是：后台管理系统的最外层布局组件保存当前主题 `theme`，深层的表格操作按钮需要根据主题显示不同颜色。中间隔着页面容器、卡片等好几层组件。为了避免逐层传 `props`，开发时改用 `provide` / `inject`。

出现的问题是：布局组件切换主题后，深层按钮的颜色没有变化。

按顺序排查：

1. 先确认键名一致：提供时用的是 `'theme'`，注入时也是 `'theme'`，没有拼写差异。
2. 再看提供出去的是什么。发现写法是 `provide('theme', theme.value)`。`theme` 是一个 `ref`，但这里传出去的是它当时的字符串值，比如 `'light'`。
3. 解释原因：字符串不是响应式的。布局组件后来把 `theme.value` 改成 `'dark'`，只是改变了布局组件自己的变量，之前提供出去的那个字符串不会跟着变，所以按钮仍然按 `'light'` 显示。
4. 修改为 `provide('theme', readonly(theme))`，直接提供 `ref` 的只读版本。后代注入到的是这个 `ref`，主题变化后按钮会更新。
5. 如果按钮需要切换主题，不让它直接修改注入的值，而是注入布局组件提供的 `setTheme` 方法，由布局组件统一修改。
6. 再检查中间层有没有也提供了同名的 `theme`。如果有，深层按钮拿到的会是更近的那一份。

另一个教学示例是：多个页面都需要当前登录用户的角色信息。这种情况更适合放进 Pinia，而不是在每个页面的外层都 `provide` 一次。`provide` / `inject` 更适合某个组件树内部的共享。

**两年经验口径**

> `provide` 和 `inject` 用于祖先组件向后代组件跨层传数据。祖先用 `provide` 提供，后代用 `inject` 按键取出，中间组件不需要转发，可以避免 `props` 逐层透传。注入时如果找不到对应的提供，会返回 `undefined`，可以设置默认值；如果多个祖先提供了同名键，取离自己最近的那个。要保持响应式，应该提供 `ref` 或 `reactive` 对象，而不是 `ref` 的 `.value`。如果后代需要修改数据，推荐由提供方提供修改方法，或者提供 `readonly` 版本，避免修改来源不清楚。父子之间直接传数据用 `props`，局部组件树跨层共享用 `provide` / `inject`，跨页面的全局状态用 Pinia。


### 4. Linux：`kill` 命令到底做了什么？信号（signal）是什么？`SIGTERM`、`SIGINT`、`SIGKILL` 有什么区别？为什么 `kill -9` 之后程序没有机会做收尾？退出码 143 和 137 分别说明什么？

**这是什么**

先把词对齐。

- **进程**（process）：一个正在运行的程序。启动一个 Java 服务，操作系统就会为它创建一个进程，并分配一个进程编号，叫 **PID**（process ID）。
- **信号**（signal）：操作系统或某个程序发给进程的一种很短的通知，意思是「发生了某件事，请你处理」。信号本身不携带业务数据，只是一个编号和一个名字。
- **`kill`**：Linux 命令，名字看起来是「杀死」，但它真正做的事情是**向指定进程发送一个信号**。默认发送的信号是 `SIGTERM`，不一定会立刻强制结束进程。

常见信号：

- **`SIGTERM`**（编号 15）：请求进程终止。这是 `kill PID` 默认发送的信号，也是 `systemctl stop`、`docker stop` 默认先发送的信号。
- **`SIGINT`**（编号 2）：中断信号。在终端里按 `Ctrl + C` 时，通常就是向前台进程发送它。
- **`SIGKILL`**（编号 9）：强制终止。
- **`SIGHUP`**（编号 1）：原意是终端挂断。一些程序收到它时会重新加载配置，而不是退出。

**为什么需要信号**

操作系统需要一种方式通知进程：请停止、请重新加载、终端断开了，等等。信号就是这种通知机制。对服务来说，收到停止信号后，如果能先做完收尾再退出，就能减少请求被中途打断、数据没写完、连接没关闭这类问题。

**简明回答**

- `kill PID` 等价于 `kill -15 PID`，发送 `SIGTERM`。
- 进程可以**捕获**（catch）或**处理** `SIGTERM`、`SIGINT` 这类信号。程序可以在收到信号后，先停止接收新请求、处理完正在进行的请求、关闭数据库连接、写完日志，然后自己退出。这就是「优雅停机」。
- `SIGKILL`（`kill -9`）**不能被进程捕获、忽略或自定义处理**。操作系统直接结束这个进程，进程没有机会执行任何收尾代码。
- 还有一个信号 `SIGSTOP` 也不能被捕获。面试中主要问 `SIGKILL`。

所以，`kill -9` 应该作为最后手段：先发 `SIGTERM`，给程序一段时间收尾；如果程序一直不退出，再考虑 `SIGKILL`。

**延伸：Java 程序收到信号后会发生什么**

JVM 收到 `SIGTERM` 或 `SIGINT` 时，会启动关闭流程，并执行程序注册的**关闭钩子**（shutdown hook）。关闭钩子是程序提前登记的一段代码，在 JVM 正常关闭时执行，用来做收尾。Spring Boot 的优雅停机，就是在这个关闭流程中停止接收新请求、等待正在处理的请求完成。

收到 `SIGKILL` 时，进程被操作系统直接结束，JVM 没有机会运行关闭钩子。

下面在本机用 OpenJDK 21 做实验。

输入：一个 Java 程序注册了关闭钩子，然后等待 60 秒。分别用 `SIGTERM`、`SIGINT`、`SIGKILL` 结束它，观察是否执行关闭钩子，以及退出码。

```java
public class SignalDemo {
    public static void main(String[] args) throws Exception {
        Runtime.getRuntime().addShutdownHook(new Thread(() ->
            System.out.println("shutdown hook: 收到停止请求，开始收尾（关闭资源、处理完手头工作）")));
        System.out.println("pid=" + ProcessHandle.current().pid() + " started");
        Thread.sleep(60_000);
        System.out.println("normal end");
    }
}
```

执行顺序说明：

1. 程序启动后，先登记关闭钩子，再打印进程号，然后睡眠 60 秒。
2. 在睡眠期间，从外部向这个进程发送信号。
3. 如果是 `SIGTERM` 或 `SIGINT`，JVM 进入关闭流程，执行关闭钩子，所以能看到 `shutdown hook` 那一行。
4. 如果是 `SIGKILL`，进程立刻结束，关闭钩子不会执行。
5. 如果一直不发信号，60 秒后程序打印 `normal end` 正常结束，此时关闭钩子也会执行。所以看到关闭钩子执行，只说明 JVM 走了正常关闭流程，不一定说明它是被信号停止的。

本机实际输出：

```text
=== SIGTERM
pid=1707638 started
shutdown hook: 收到停止请求，开始收尾（关闭资源、处理完手头工作）
exit=143

=== SIGINT
pid=1707686 started
shutdown hook: 收到停止请求，开始收尾（关闭资源、处理完手头工作）
exit=130

=== SIGKILL
pid=1707859 started
shell exit=137
```

**延伸：退出码 143、137、130 是怎么来的**

**退出码**（exit code）是进程结束时交给操作系统的一个数字，用来表示它是怎么结束的。在 shell 中，如果进程是被信号结束的，退出码通常是 **128 加上信号编号**：

- `SIGTERM` 是 15，128 + 15 = **143**。
- `SIGINT` 是 2，128 + 2 = **130**。
- `SIGKILL` 是 9，128 + 9 = **137**。

边界：

1. **143 通常表示进程被 `SIGTERM` 请求停止后结束**。正常发布、重启时看到 143，不一定是故障。
2. **137 表示进程被 `SIGKILL` 强制结束**。但这不一定是人为执行了 `kill -9`。第 4 周讲过，容器超出内存限制被系统杀掉时，常见退出码也是 137；`docker stop` 等待超时后也会发送 `SIGKILL`。所以 137 不能单独证明是内存问题，要结合日志和其他指标判断。
3. **程序自己也可以返回非零退出码**。如果程序捕获信号后自己决定返回某个退出码，结果就不一定是 128 加信号编号。

**延伸：容器和 systemd 中的信号**

- **容器里的 1 号进程**：容器启动时执行的主进程，PID 是 1。`docker stop` 把停止信号发给 1 号进程。Linux 对 1 号进程有特殊处理：如果 1 号进程没有安装某个信号的处理函数，这个信号默认可能不起作用。Java 程序通常会安装自己的信号处理，所以一般能收到 `SIGTERM`。但如果启动命令是 shell 形式，比如 `ENTRYPOINT java -jar app.jar` 由 shell 启动，而 shell 没有把信号转交给 Java，Java 就可能收不到停止信号，最后等到超时被 `SIGKILL`。第 4 周讲 Dockerfile 时提到过，推荐使用 exec 形式，比如 `ENTRYPOINT ["java", "-jar", "app.jar"]`，让 Java 直接成为 1 号进程。
- **systemd**：Linux 上管理服务的系统程序。停止服务时，它通常先发送 `SIGTERM`，等待一段时间；超时后发送 `SIGKILL`。等待时间由配置决定。
- **`kill -0 PID`**：不发送真正的终止信号，只检查这个进程是否存在、当前用户是否有权限给它发信号。常用于脚本里判断进程是否还活着。

**延伸：对比**

| 信号 | 编号 | 常见来源 | 进程能否处理 | shell 中常见退出码 |
| --- | --- | --- | --- | --- |
| `SIGHUP` | 1 | 终端挂断 | 能 | 129 |
| `SIGINT` | 2 | 终端 `Ctrl + C` | 能 | 130 |
| `SIGKILL` | 9 | `kill -9`、超时强杀、内存不足被杀 | 不能 | 137 |
| `SIGTERM` | 15 | `kill` 默认、`systemctl stop`、`docker stop` | 能 | 143 |

**教学示例：发布新版本时，旧的 Java 服务被停止，正在处理的订单请求中途失败**

一个教学示例是：发布新版本时，运维脚本停止旧的 Java 服务。发布后发现，停止那一刻正在处理的部分订单请求失败了，日志里也没有看到服务的收尾日志。

按顺序排查：

1. 先看旧进程的退出码。假设是 137，说明进程是被 `SIGKILL` 结束的。
2. 查停止脚本。发现脚本里直接写了 `kill -9 $PID`，所以进程没有机会执行关闭钩子和优雅停机。
3. 改成先发送 `SIGTERM`：`kill $PID`，然后等待一段时间，循环检查进程是否已经退出。
4. 确认 Spring Boot 开启了优雅停机配置（例如 `server.shutdown=graceful`，并设置等待时间），让它在收到停止信号后停止接收新请求，并等待正在处理的请求完成。
5. 如果等待超时进程仍未退出，再发送 `SIGKILL`，并记录日志，方便之后查明为什么没有正常退出。
6. 如果服务运行在容器里，再检查 Dockerfile 的启动方式是否让 Java 能收到 `SIGTERM`，以及 `docker stop` 的等待时间是否足够。

另一个教学示例是：服务突然退出，退出码是 137，有人直接判断为「有人手动 `kill -9`」。排查时同时查看系统日志、容器的内存限制和内存使用情况，才判断是内存超限被系统杀掉，还是停止超时被强制结束。137 只说明被 `SIGKILL` 结束，不能单独说明原因。

**两年经验口径**

> `kill` 的作用是向进程发送信号，默认发送 `SIGTERM`，编号 15。`SIGTERM` 和 `SIGINT` 可以被进程捕获和处理，Java 收到后会进入关闭流程并执行关闭钩子，所以可以做优雅停机。`SIGKILL` 编号 9，不能被捕获，操作系统会直接结束进程，程序没有机会收尾，所以一般先用 `SIGTERM`，超时后再考虑 `kill -9`。进程被信号结束时，shell 里的退出码通常是 128 加信号编号，所以 `SIGTERM` 常见 143，`SIGINT` 常见 130，`SIGKILL` 常见 137。137 也可能来自容器内存超限被杀或停止超时，不能只凭退出码判断原因。容器部署时还要确认 Java 能收到 `SIGTERM`，避免 shell 形式启动导致信号没有转交。

## 今天动手

今天是第 6 周第 4 天，继续做综合错题与高频题轮换。动手练习放在本机或一次性的测试环境里做，不要在生产库上执行会真正修改数据的语句，也不要在生产服务器上对正在运行的服务发送停止信号。

如果本机能运行 Java，可以写几个字段数量不同的小类，用 JOL 打印对象布局，对照对象头、字段、对齐填充各占多少字节，再对一个对象调用 `hashCode()` 前后各打印一次，看 Mark Word 的变化。然后口头说明为什么一个只有一个 `int` 字段的对象通常是 16 字节。

如果本地有 MySQL 测试库，可以建一张订单表并加上 `user_id` 索引，对「按用户查询并按创建时间排序」的语句执行 `EXPLAIN`，记录 `type`、`key`、`rows` 和 `Extra`。再加上 `(user_id, created_at)` 联合索引后重新执行，对比 `Extra` 里的排序信息是否变化。口头说明每一列的含义，以及 `rows` 为什么只是估算。

在本地 Vue3 项目里，写一个三层嵌套的组件：最外层提供一个 `ref` 主题，最里层注入并显示。先直接提供 `ref`，切换主题看最里层是否更新；再改成提供 `ref` 的 `.value`，对比结果。然后让中间层也提供同名的键，看最里层取到哪一份。

在本机写一个注册了关闭钩子的小 Java 程序，分别用 `kill`、`kill -2`、`kill -9` 结束它，观察关闭钩子是否执行，以及退出码是不是 143、130、137。口头说明为什么 `kill -9` 之后没有收尾日志。

如果前两天的 `Integer` 缓存、`ORDER BY`、路由模式、软硬链接、`CopyOnWriteArrayList`、跳表、`COUNT` 或事务回滚规则，还有自己复述不顺的题目，也可以夹在今天的练习后面，按时间线再讲一遍。
