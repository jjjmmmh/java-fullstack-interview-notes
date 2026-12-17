# 2026-12-05 第 5 周第 4 天：线程死锁、JOIN 优化、配置类模式、Composition API

今天是 **12 月 5 日，第 5 周第 4 天**。从 11 月 4 日开始的四周冲刺已经在 12 月 1 日收束，按计划继续做综合错题与高频题轮换：不再围着当周一个专题加码，而是从 Java、JVM、MySQL、Redis、Spring、Vue、Linux、Docker 这些已经铺过的方向里，抽出还没单独讲透、但面试里很常见的题，并避开最近两天刚讲过的原题。昨天是 `synchronized` 锁升级、InnoDB 行锁与索引、Vue3 的 `v-model`，以及 Dockerfile 的 `ENTRYPOINT` 与 `CMD`，今天不再沿锁形态、行锁、组件双向绑定和容器启动命令往下堆。四道题分别是：Java 里两条或多条线程互相拿着对方需要的锁，怎样形成死锁、怎么用线程栈把它找出来、怎么预防；MySQL 做多表关联时，记录是按什么顺序被拼起来的，为什么常说「小表驱动大表」；Spring 的 `@Configuration` 和 `@Component` 差在哪，配置类里互相调用 `@Bean` 方法时，什么情况下会拿到容器里的同一个对象；以及 Vue3 的 Composition API 和 Options API 各按什么方式组织代码，`setup` 什么时候执行，为什么要用组合函数。

以下案例都是**教学示例**，用来理解问题，不是核实过的事故，也不要直接当作自己的项目经历。

### 1. Java 里线程死锁是怎么产生的？怎么用 jstack 排查？怎么预防？

**这是什么**

先把今天会反复出现的词说清楚。第 3 周第 2 天讲过 **MySQL 死锁**：那是数据库事务在抢行锁时形成了环。今天讲的是另一件事：**Java 线程死锁**。两者都会让互相等待的双方一直走不下去，但锁的对象、查看方法和预防手段都不一样，不要把两天的答案混成一套。

同一进程里可以同时推进的多条执行路径叫**线程**。如果多条线程会改同一份共享数据，就需要加锁，让同一时刻只有一个线程能进入那段改数据的代码。这段被保护的代码叫**临界区**。`synchronized` 或 `ReentrantLock` 都是常用的加锁方式。线程要进临界区，必须先得到对应的锁；离开时再放开。

**死锁**指的是：两条或多条线程，每条都已经拿着自己的锁，同时又在等对方手里的锁，等待关系刚好围成一圈。圈里谁也不肯先放手，于是谁也无法继续往下执行。程序往往不会立刻报错退出，而是一部分请求一直卡住，线程数和连接数慢慢堆起来。

最典型的形成方式，是两把锁的获取顺序相反。线程 A 先拿到锁 1，再去拿锁 2；线程 B 先拿到锁 2，再去拿锁 1。只要两边都已经走过「拿到第一把、还没拿到第二把」这一步，环就形成了。

**为什么需要弄清这件事**

两年经验的面试里，问死锁很少只想听「就是互相等待」。更常见的是看你能不能：用一个具体的加锁顺序把环讲出来；说出怎么在不停机或少干扰的前提下拿到**线程转储**（thread dump，也就是某一时刻每条线程正在干什么、在等哪把锁的快照）；从快照里认出死锁报告；再给出可落地的预防办法，而不是只说「小心一点」。

它也和第 1 周第 3 天的 `synchronized` / `ReentrantLock`、昨天的锁升级不是同一层问题。锁升级说的是同一把锁在虚拟机内部会从较轻的形态变成较重的形态；死锁说的是**多把锁之间的获取顺序**出了环。形态再优化，也解不开已经形成的等待环。

还要和另外两种「看起来像卡住」的情况分开。**活锁**是线程没有在睡眠，一直在重试，但谁也做不成事，例如双方都在谦让、不断放开锁再去抢。**饥饿**是有的线程一直抢不到锁或一直排不到队。它们和死锁一样都会让业务走不动，但线程转储里不一定会出现「Found one Java-level deadlock」这样的明确报告。

**具体按什么顺序发生**

下面这段代码的输入是：两个线程几乎同时启动，一个走 `transferAToB()`，一个走 `transferBToA()`，两把锁的获取顺序刚好相反。`sleep()` 只是为了把「已经拿到第一把锁、还没拿到第二把锁」这个窗口放大，让死锁更容易稳定出现。它不是死锁的必要条件，只是演示用的。

```java
public class DeadlockDemo {
    private final Object lockA = new Object();
    private final Object lockB = new Object();

    public void transferAToB() {
        synchronized (lockA) {
            sleepQuietly(200);
            synchronized (lockB) {
                System.out.println("A to B done");
            }
        }
    }

    public void transferBToA() {
        synchronized (lockB) {
            sleepQuietly(200);
            synchronized (lockA) {
                System.out.println("B to A done");
            }
        }
    }

    private static void sleepQuietly(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        DeadlockDemo demo = new DeadlockDemo();
        new Thread(demo::transferAToB, "worker-1").start();
        new Thread(demo::transferBToA, "worker-2").start();
    }
}
```

执行顺序可以按下面理解：

1. `worker-1` 进入 `transferAToB()`，先对 `lockA` 加锁，成功；随后睡眠 200 毫秒。
2. 与此同时，`worker-2` 进入 `transferBToA()`，先对 `lockB` 加锁，成功；随后也睡眠。
3. `worker-1` 醒来后要再对 `lockB` 加锁，但 `lockB` 还在 `worker-2` 手里，于是 `worker-1` 进入等待。
4. `worker-2` 醒来后要再对 `lockA` 加锁，但 `lockA` 还在 `worker-1` 手里，于是 `worker-2` 也进入等待。
5. 两边都在等对方先放手，而放手又发生在内层锁拿到并退出之后。于是两行 `println` 都不会出现，`main` 所在进程也不会自己结束。这就是一个已经形成的死锁。

线上当然不会故意 `sleep`，但「先锁订单再锁库存」和「先锁库存再锁订单」如果同时发生，窗口同样存在。只要业务路径里有两把以上的锁，并且不同路径的加锁顺序没有统一约定，就可能走进这个环。

排查时，先在本机或测试环境确认进程还活着、只是部分线程不再往前走，再取线程转储。常见做法是：

1. 用 `jps -l` 或 `ps` 找到 Java 进程号。进程号就是操作系统给这个进程的编号。
2. 用 `jstack 进程号`，或 `jcmd 进程号 Thread.print`，把当前所有线程的栈打印出来。这两种方式拿到的都是线程转储，不是改代码，也不会自动把死锁解开。
3. 在输出里先搜 `Found one Java-level deadlock`。虚拟机如果已经识别出 Java 层面的锁环，会把互相等待的线程名、各自持有的锁、正在等待的锁列出来。
4. 即使没有这句总报告，也可以看线程状态：长期 `BLOCKED` 表示在等进入 `synchronized`；如果用的是 `ReentrantLock`，常见是 `WAITING` 或 `TIMED_WAITING`，栈里会出现 `AbstractQueuedSynchronizer` 或 `lock()`。再顺着「waiting to lock ... which is held by ...」把持有者对上号。
5. 把栈和业务方法对上：是哪两个锁对象、分别在哪条业务路径里获取、为什么顺序相反。定位的是加锁顺序，而不是先去调线程池大小。

`jstack` 只是给当时拍一张快照。拍的时候如果环还没形成，报告里可能暂时看不到死锁。可以隔一段时间再取一次，对比哪些线程一直停在同一处。不要在生产上高频、连续地打转储，本身也会占用一些资源；先在测试环境把命令练熟，生产上按需要、有间隔地取。

**对比和边界**

- **Java 线程死锁和 MySQL 死锁不要混用一套口令**：InnoDB 默认会做死锁检测，发现环后通常会选一个事务回滚，并报类似 `Deadlock found when trying to get lock` 的错误。Java 的 `synchronized` 不会在形成环之后自动替你解开，线程会一直等下去。排查入口也不同：数据库那边看 `SHOW ENGINE INNODB STATUS`，Java 这边看线程转储。
- **四个必要条件帮你理解，但不能只背名词**：同一把锁同一时刻只能被一个线程持有；线程可以拿着已经获得的锁再去等另一把；已经拿到的锁不能被别人强行夺走；等待关系形成环。预防的实用抓手，通常是破坏「加锁顺序不一致」和「拿着锁再去等另一把锁」这两点。
- **统一加锁顺序是最稳的预防办法**：例如转账时永远先锁账号编号较小的那一边，再锁较大的一边。这样两条路径都按同一方向进入，就不会围成环。顺序规则要写进代码约定，而不是靠开发人员临场记住。
- **`tryLock` 可以避免「一直死等」，但要处理好回退**：`ReentrantLock.tryLock(超时时间)` 在限时内拿不到就返回失败，此时必须放开自己已经持有的锁，稍后再按同一套规则重试。只写 `tryLock`、失败后既不释放也不重试，会留下更难查的中间状态。
- **持有锁时不要调用不确定耗时、也不确定会不会再加锁的代码**：例如拿着订单锁去调远程接口、发消息、进另一段可能加锁的公共方法。等的时间变长，环更容易形成，出问题后栈也会更难看懂。临界区里只做改共享数据所必需的步骤。
- **还有一种更隐蔽的交叉等待：锁和线程池、连接池缠在一起**：线程 A 拿着业务锁，再去连接池里借数据库连接；线程 B 已经借走了连接，正在等那把业务锁。看起来不像「两把 `synchronized`」，但等待关系同样能成环。这类问题要一起看线程转储和连接池借还情况，而不是只搜 `synchronized`。
- **工具能证明「现在有环」，不能代替修复顺序**：看到报告只是第一步。真正要改的是业务里的加锁约定，或缩小锁的范围。不要指望靠重启「碰一下」作为长期方案，重启只能暂时把已经卡住的线程清掉。

**教学示例：退款和转账按相反顺序锁两个账户，高峰时部分请求永久卡住**

一个教学示例是：账户服务里，转账接口先锁转出账户、再锁转入账户；退款冲正接口先锁被退账户、再锁原转出账户。日常流量低时，两条路径很少重叠，测试也过了。某次活动高峰，同一对账户上同时进来一笔转账和一笔冲正，两个线程各自拿到了第一把账户锁，再去等第二把，请求一直不返回。监控上不是 CPU 打满，而是部分接口耗时持续走高，线程池里等待的任务越来越多。

处理顺序是：先确认进程还在、接口没有自己抛错；在测试环境用同样的两个接口对同一对账户并发调用，稳定复现卡住；然后用 `jstack` 或 `jcmd Thread.print` 取线程转储，看到 `Found one Java-level deadlock`，两个工作线程分别持有一个账户对象上的锁、并等待另一个。接着对比两条业务路径的加锁顺序，改成统一按账户编号从小到大加锁，再用同样的并发请求确认转储里不再出现这个环，接口也能正常返回。最后补一条回归：专门覆盖「同一对账户上转账和冲正同时发生」。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> Java 线程死锁是两条或多条线程互相持有对方还需要的锁，等待关系围成一圈，谁也无法继续。最常见的原因是不同代码路径对多把锁的获取顺序不一致。它和 InnoDB 死锁不一样：数据库往往会检测并回滚其中一个事务，`synchronized` 形成环后通常不会自动解开。排查先取线程转储，优先看有没有 Found one Java-level deadlock，再把持有的锁、等待的锁和业务方法对上。预防优先统一加锁顺序，例如按账户编号排序后再锁；必要时用 tryLock 加超时和回退，并避免拿着锁去做远程调用。两年经验要能讲清形成步骤，能看懂一份 jstack，也能说出锁和连接池交叉等待这种不那么直观的环。

### 2. MySQL 的 JOIN 是怎么执行的？为什么常说「小表驱动大表」？怎么优化？

**这是什么**

数据库里的一张**表**，可以先理解成带行列的数据清单。业务上经常要同时用到两张表里的信息，例如订单表里只有用户编号，用户的姓名在用户表里。这时候就会写 **JOIN**，也就是关联查询：按指定条件，把两张表中能配得上的行拼成结果里的一行。

`ON` 后面的条件说明「怎样算配得上」，最常见的是等值关联，例如 `orders.user_id = users.id`。`WHERE` 则是在关联前后再过滤，例如只要最近一周、状态为已支付的订单。面试里说的「JOIN 怎么执行」，问的不是 `JOIN` 这个词怎么拼，而是数据库引擎真正拿出这些行时，按什么顺序读表、有没有用到索引、为什么有的写法很快、有的写法会扫很多遍。

这里的**索引**仍然是第 1 周讲过的那种「目录」：InnoDB 常用 B+树把某列的值组织起来，让数据库能按值快速定位到行，而不必每次都把整张表从头扫到尾。昨天讲过，行锁也常跟索引有关；今天只把索引用在「关联时怎么查找另一张表」这件事上。

**为什么需要弄清这件事**

列表页、后台报表、导出任务里，最常见的变慢点之一就是多表关联。只说「给字段加个索引」不够，还要说清楚：谁先被读，谁后被读，后被读的那张表能不能靠索引定位。这就是「驱动表」和「被驱动表」要分清的原因。

**驱动表**（也叫外表、外层表）是关联时先走的那张表：数据库先从这里取出一批行，再拿每一行到另一张表里找匹配。后被查找的那张表叫**被驱动表**（内表）。所谓「小表驱动大表」，不是字面上谁的磁盘文件更小，而是：经过 `WHERE` 条件过滤之后，先走的那一边行数更少，而且到大表那边查找时最好能走索引。外层循环次数少，内层又是点查而不是全表扫描，整体成本才能降下来。

还要记住：你在 SQL 里先写哪张表，并不等于优化器一定会先读哪张表。**优化器**是数据库里负责挑选执行方式的组件，它会根据表的统计信息估算成本，再决定关联顺序和是否使用索引。要用 `EXPLAIN` 看真正的执行计划，而不是只看语句的书写顺序。

**具体按什么顺序发生**

先看一条很常见的查询。输入是：查出 12 月 1 日之后、状态为 1 的订单，并带上用户名。

```sql
EXPLAIN
SELECT o.id, o.amount, u.name
FROM orders o
JOIN users u ON u.id = o.user_id
WHERE o.create_time >= '2026-12-01'
  AND o.status = 1;
```

如果优化器选择先读 `orders`（过滤后只剩不多的订单），再按 `user_id` 去 `users` 的主键里查找，执行顺序可以按下面理解：

1. 先在订单表上，用时间、状态这些条件尽量缩小范围，得到驱动表的结果集。如果 `create_time`、`status` 上有合适的索引，这一步就不必扫整张订单表。
2. 对驱动表里的**每一行**，拿出 `user_id`，到用户表里查找 `id = 这个用户编号` 的行。用户表如果以 `id` 为主键，这一步通常是主键点查，成本很低。
3. 把订单列和用户名拼成结果行。所有驱动表中的行都处理完，查询结束。

这就是面试里常说的 **Index Nested-Loop Join**（索引嵌套循环关联）：外层循环次数等于驱动表过滤后的行数，内层每次用索引定位，不必为每一笔订单扫一遍整张用户表。

如果被驱动表的关联列上没有索引，事情会变成另一种 nested-loop：每拿出一张订单，就在用户表上扫一遍，直到找到匹配行。订单过滤后有 1 万行，用户表有 100 万行，就可能出现「一万乘一百万」量级的比较。这时你会在 `EXPLAIN` 里看到被驱动表的 `type` 很差，例如 `ALL`，`rows` 估算也很大。

MySQL 8.0 起，对不少等值关联，如果走索引嵌套循环并不合适，还可能改用 **Hash Join**（哈希关联）。可以先把它理解成：把相对较小的那一边在内存里建成一张「用关联键快速查找」的哈希表，再用另一边的行去探测这张表。它适合「两边都比较大，而且被驱动表没法靠索引点查」的等值关联。哈希表会占用内存，空间受 `join_buffer_size` 一类配置约束；不够用时会落到磁盘辅助，性能会下降。不要把 Hash Join 说成「一定比有索引的嵌套循环更快」——关联列上有合适索引时，索引嵌套循环仍然常常是更好的选择。

读 `EXPLAIN` 时，建议按这个顺序看，而不是只盯着某一列：

- **table**：每一行代表执行计划里的一张表，上面的通常更接近先被读的驱动表，下面的是后续被关联的表。具体以你用的 MySQL 版本和 `EXPLAIN` 格式为准，有疑问时结合 `EXPLAIN ANALYZE` 或 `SHOW WARNINGS` 里的执行描述。
- **type**：这张表的访问方式。被驱动表上看到 `ref`、`eq_ref`、`const`，通常表示按索引查找；`ALL` 表示整表扫描。`eq_ref` 很常见于「用主键或唯一键，最多匹配一行」。
- **key** 和 **possible_keys**：实际用了哪一个索引，以及还可能用哪些。`key` 为 `NULL` 又要关联大表，就要警惕。
- **rows**：优化器估算要检查的行数，不是最终返回给客户端的行数。它用来比较计划，不是精确计数。
- **Extra**：附加信息。例如 `Using where`、`Using index`（只读索引就够了，不必回表，第 1 周第 5 天讲过）、以及和连接缓存、Hash Join 有关的说明。看到被驱动表整表扫描，再叠加很大的 `rows`，就要优先回到关联列索引和过滤条件上。

**对比和边界**

- **「小表驱动大表」说的是过滤后的行数，不是表的原始大小**：一张上亿行的订单表，如果 `WHERE` 之后只剩 200 行，它作为驱动表是合理的；一张看起来很小的字典表，如果没有有效过滤、又要作为外层去探一张没有索引的大表，仍然会很慢。先看过滤条件，再看谁适合当驱动表。
- **书写顺序不等于执行顺序**：把 `users` 写在前面，优化器仍可能先走 `orders`。不要靠把表名换来换去「碰」性能，除非你已经用 `EXPLAIN` 证实计划不对，并且清楚自己在做什么。`STRAIGHT_JOIN` 可以强制按书写顺序关联，这是最后才用的手段，统计信息过期或只能临时绕过错误计划时才考虑，不是日常写法。
- **内连接和外连接能调整的顺序不一样**：`INNER JOIN` 时优化器可以按成本决定谁当驱动表；`LEFT JOIN` 要保留左边没有匹配到的行，通常不能把左右两边随便对调。不要把「小表驱动大表」理解成可以把 `LEFT JOIN` 的表任意换位。改写前先确认连接类型，再看 `EXPLAIN`。
- **被驱动表的关联列上要有索引，而且类型要一致**：`orders.user_id` 和 `users.id` 如果一个是整数、一个是字符串，比较时可能发生类型转换，索引就用不上，昨天和更早讲索引失效时也遇到过类似边界。字符集、排序规则不一致，同样可能让本该走索引的关联变成扫描。
- **先过滤，再关联，避免过早把大结果集展开**：能写在单表 `WHERE` 里的条件，不要等到关联完成后再过滤。子查询、临时表、在关联列上套函数，都可能让优化器没法选索引嵌套循环。
- **多表关联是把上面的过程再接一遍**：三张表就是两次关联。每一跳都要问：这一跳的被驱动表能不能用索引定位？中间结果是不是已经被过滤到足够小？不要指望只给其中一张表加一个无关索引就解决整条语句。
- **`SELECT *` 会放大关联的成本**：关联已经要把多张表的行拼起来，再把用不到的列一并读出，I/O 和临时空间都会上去。只取需要的列，也能让「只走索引就够了」的机会更多一点。
- **优化器依赖统计信息**：表数据量变化很大却长期没有更新统计信息，`rows` 估计会偏，驱动表选择也可能偏。遇到「同一条 SQL，数据量大了之后突然选错计划」，要检查统计信息是否还可靠，而不是先加 `STRAIGHT_JOIN`。

**教学示例：运营报表把订单、用户、商品直接关联，被驱动表没有可用索引，导出跑了十几分钟**

一个教学示例是：后台要导出「某段时间内已支付订单 + 用户名 + 商品标题」。开发先在测试库用很小的数据量写了三表 `JOIN`，秒级返回，就上了预发。正式导出时订单表已经很大，页面一直转圈，数据库 CPU 升高，同样时间段的普通下单也变慢。

处理顺序是：先把这条导出 SQL 拿到测试环境，加上同样的时间条件和 `EXPLAIN`。计划里订单表过滤后行数已经不少，到商品表、用户表的关联列上 `type` 是 `ALL`，`key` 是 `NULL`。也就是说，每一张订单都在商品表或用户表上扫很大一段，甚至整表扫描。接着核对表结构，发现 `orders.user_id`、`orders.sku_id` 在被驱动的那一侧没有对应索引，或类型和主键不一致。补上类型匹配的索引后再次 `EXPLAIN`，被驱动表变为 `eq_ref` 或 `ref`，`rows` 明显下降；用同样的时间范围在测试库试跑，耗时回到可接受范围，再安排在业务低峰做一次有限行数的预发验证。同时给导出加上时间范围限制和分页或分批，避免一次关联解开几个月的数据。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> JOIN 是按条件把多张表的行拼起来。MySQL 里最常见的执行方式是嵌套循环：先取驱动表中过滤后的行，再逐行到被驱动表里找匹配。「小表驱动大表」指的是过滤后行数少的一边做驱动表，而且被驱动表的关联列最好能走索引，也就是 Index Nested-Loop Join。没有可用索引时，内层可能变成反复全表扫描；MySQL 8.0 对部分等值关联也会改用 Hash Join，但它不是「可以不建索引」的理由。书写顺序不等于执行顺序，要以 EXPLAIN 里的 table、type、key、rows 为准。两年经验要能看着执行计划说出谁在驱动谁、被驱动表为什么慢，以及先补关联列索引、再收紧过滤条件，而不是只说把小表写在前面。

### 3. Spring 里 @Configuration 和 @Component 有什么区别？Full 模式和 Lite 模式是什么？为什么配置类里调用 @Bean 方法，有时会得到两个对象？

**这是什么**

Spring 启动时会创建一个**容器**，里面放的一个个被它创建、注入、销毁的对象叫 **Bean**。你在业务里注入的订单服务、数据源、Redis 模板，通常都是容器里的 Bean。默认情况下，常见 Bean 是**单例**：同一类型在容器里只保存一份，谁注入都拿到同一个对象。

`@Component` 的意思是：把这个类交给 Spring 扫描并注册成一个 Bean。`@Service`、`@Repository`、`@Controller` 都是它在不同职责上的专用写法，扫描方式类似。

`@Bean` 写在方法上，意思是：这个方法的返回值要交给容器，成为一份 Bean。方法名通常就是 Bean 的名字。这类方法本来应该写在配置类里，由容器在需要时调用，而不是你在业务代码里自己 `new`。

`@Configuration` 用来标记配置类。它本身也带有 `@Component` 的元注解，所以配置类也会被扫描到。和普通 `@Component` 相比，它还多了一层对 `@Bean` 方法的特殊处理。面试里说的 **Full 模式**和 **Lite 模式**，指的就是：配置类上的 `@Bean` 方法，在互相调用时，到底要不要经过容器，保证拿到的是同一份单例。

**为什么需要弄清这件事**

很多人会在一个类里写两个 `@Bean`：先创建一个连接工厂，再创建一个用到这个工厂的模板。第二个方法里如果直接调用第一个方法，按普通 Java 语义，那就是再执行一次方法，往往会再 `new` 出一个新对象。可是在 Spring 里，你通常希望第二处拿到的，就是容器里已经注册的那一份工厂，而不是另造一份。

Full 模式会把这件事做成「方法互调也走容器」；Lite 模式则更接近普通 Java 调用。如果弄混，表面上应用能启动，运行时却可能出现：模板用的连接工厂和你注入到别处的那份不是同一个，连接参数、销毁回调或单例假设都会悄悄失效。这类问题不报明显的启动错，但排起来很耗时间。

**具体按什么顺序发生**

先看 Full 模式。输入是：一个标了 `@Configuration` 的配置类，里面有两个 `@Bean` 方法，后一个通过方法调用拿到前一个的返回值。

```java
@Configuration
public class RedisConfig {
    @Bean
    public RedisConnectionFactory redisConnectionFactory() {
        return new LettuceConnectionFactory();
    }

    @Bean
    public RedisTemplate<String, String> redisTemplate() {
        RedisTemplate<String, String> template = new RedisTemplate<>();
        template.setConnectionFactory(redisConnectionFactory());
        return template;
    }
}
```

执行顺序可以按下面理解：

1. 容器扫描到 `RedisConfig`。因为这是完整的 `@Configuration`（也就是 `proxyBeanMethods` 默认为 `true` 的 Full 模式），Spring 不会直接用你写的这个类来当配置对象，而会用 **CGLIB** 给它做一个子类。CGLIB 是一种在运行时生成子类、并在方法调用前后插入逻辑的技术。第 2 周第 2 天讲 AOP 时已经见过它。
2. 真正放进容器的配置对象，是这个子类的实例。你在 `redisTemplate()` 里调用 `redisConnectionFactory()`，走的不是「普通 Java 再执行一遍方法体」，而是子类里被增强过的方法。
3. 增强逻辑会先问容器：名叫 `redisConnectionFactory` 的 Bean 有没有已经创建好？如果有，就直接返回那一份，不再进你写的方法体去 `new`。如果还没有，才调用原来的方法体创建一次，注册进容器，再返回。
4. 因此，`RedisTemplate` 用到的工厂，和别人通过 `@Autowired RedisConnectionFactory` 注入到的工厂，是同一个单例。这就是 Full 模式要保证的事。

再看 Lite 模式。下面两种常见写法都会进入 Lite 模式：把同样的 `@Bean` 方法放到 `@Component` 类里；或者写成 `@Configuration(proxyBeanMethods = false)`。

```java
@Component
public class RedisConfigLite {
    @Bean
    public RedisConnectionFactory redisConnectionFactory() {
        return new LettuceConnectionFactory();
    }

    @Bean
    public RedisTemplate<String, String> redisTemplate() {
        RedisTemplate<String, String> template = new RedisTemplate<>();
        template.setConnectionFactory(redisConnectionFactory());
        return template;
    }
}
```

执行顺序会变成：

1. 这个类按普通 `@Component` 被创建，**不会**为了 `@Bean` 方法互调再做一层 CGLIB 增强。
2. 容器仍然会分别调用 `redisConnectionFactory()` 和 `redisTemplate()`，把返回值注册成两个 Bean。
3. 但 `redisTemplate()` 方法体里那句 `redisConnectionFactory()`，只是一次普通的 Java 方法调用。它会再执行一遍方法体，再 `new` 出一个连接工厂。
4. 结果是：容器里注册了一份工厂 Bean；`RedisTemplate` 内部却握着另一份没走容器生命周期的工厂。表面上两个方法都「成功了」，实际上单例、销毁、统一配置都可能只作用在其中一份上。

更稳妥、而且在 Full 和 Lite 下行为一致的写法，是**不要在方法体里互调，而是让 Spring 把依赖作为参数注入进来**：

```java
@Configuration(proxyBeanMethods = false)
public class RedisConfigLiteSafe {
    @Bean
    public RedisConnectionFactory redisConnectionFactory() {
        return new LettuceConnectionFactory();
    }

    @Bean
    public RedisTemplate<String, String> redisTemplate(RedisConnectionFactory factory) {
        RedisTemplate<String, String> template = new RedisTemplate<>();
        template.setConnectionFactory(factory);
        return template;
    }
}
```

这里的输入是：第二个方法声明了一个 `RedisConnectionFactory` 参数。执行时，容器会先确保工厂 Bean 已经存在，再把它传进来。这不是普通的 Java 互相调用，因此不依赖 Full 模式的方法拦截。Spring Boot 后续版本的自动配置里，大量使用 `proxyBeanMethods = false`，正是因为这种参数注入已经足够表达依赖，还能少做一层 CGLIB 子类，启动更轻。

**对比和边界**

- **`@Configuration` 默认是 Full，`@Component` 上的 `@Bean` 是 Lite**：不是「`@Component` 不能写 `@Bean`」，而是它不会对 `@Bean` 方法互调做容器级的单例拦截。能工作，不等于和 `@Configuration` 行为相同。
- **`@Configuration(proxyBeanMethods = false)` 也是 Lite**：这是官方鼓励的一种加速启动的方式，前提是 `@Bean` 之间的依赖用参数注入来表达，而不是 `this.xxx()`。把它抄过来以后，如果还保留方法互调，就会重新踩到「两份对象」的坑。
- **`@SpringBootApplication` 本身带有配置类含义**：启动类通常是一个 `@Configuration`。不要在启动类里堆很多 `@Bean` 还互相调用，后面又把其中一部分挪到 `@Component` 里，两边的模式不一致，问题会更难发现。
- **Full 模式不是没有成本**：要生成子类、拦截方法，配置类本身也有约束，例如不要把配置类声明为 `final`（CGLIB 需要能做子类），也不要在构造阶段做过多重逻辑。配置类之间如果循环调用 `@Bean` 方法，照样会遇到循环依赖，不是 Full 模式就能自动解开。
- **不要把这件事和 Bean 的作用域、循环依赖混为一谈**：第 2 周第 1 天附近讲过循环依赖，第 3 周第 6 天讲过作用域。Full / Lite 只回答「`@Bean` 方法被另一处用 Java 方式调用时，还走不走容器」。作用域是「要不要每个注入点一份新的」，循环依赖是「两个 Bean 创建时互相等对方」。
- **普通业务类应继续用 `@Component` / `@Service`，不要为了「看起来像配置」就乱加 `@Configuration`**：`@Configuration` 的增强是为 `@Bean` 方法准备的。一个订单服务上贴 `@Configuration`，既没有带来正确的 `@Bean` 语义，还可能让人误以为它会按配置类被代理。
- **要确认是不是同一份对象，用身份比较，不要只用日志「都创建过」**：可以在测试里注入工厂和模板，比较 `template.getConnectionFactory() == factory` 是否为真。日志里出现两次构造，不一定等于容器里有两份 Bean，也可能是方法互调又 `new` 了一次未注册的对象。

**教学示例：把 Redis 配置写在 @Component 里并用方法互调，模板连上的不是容器里那份工厂**

一个教学示例是：项目把 Redis 的连接工厂和 `RedisTemplate` 都写在一个标了 `@Component` 的类里，模板方法内部直接调用 `redisConnectionFactory()`。开发在工厂方法里设置了超时、连接池大小，并以为所有 Redis 操作都会共用这一份。本地用一个简单的读写接口测试也通过了。后来要在停止服务时优雅关闭连接，或在另一个组件里直接注入 `RedisConnectionFactory` 做运维检查，发现注入到的工厂和 `RedisTemplate` 实际在用的不是同一个对象：一边已经关闭，另一边还握着自己方法里新创建的那一份，排查「配置明明改了为什么这儿没生效」时走了弯路。

处理顺序是：先在测试里比较两处拿到的工厂是不是同一个引用；确认配置类是 `@Component` 还是默认 Full 的 `@Configuration`；把 `@Bean` 依赖改成方法参数注入，必要时把类改回 `@Configuration`，或显式写成 `@Configuration(proxyBeanMethods = false)` 并去掉方法互调。再跑同样的比较和一次实际读写、关闭流程，确认只有一份工厂进入容器，也只有这一份被模板使用。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> @Configuration 默认是 Full 模式，Spring 会用 CGLIB 增强配置类，@Bean 方法互调时先问容器，保证拿到同一份单例。@Component 上的 @Bean，以及 @Configuration(proxyBeanMethods = false)，是 Lite 模式：方法互调就是普通 Java 调用，可能再 new 出一份不在容器里的对象。更稳的写法是让依赖以 @Bean 方法参数的形式注入，这样 Full 和 Lite 都安全，也和现在 Spring Boot 自动配置的习惯一致。两年经验要能讲清两种模式差在哪一层，能指出「模板里的工厂和注入到的工厂不是同一个」这种现场，而不是只背「配置类要加 @Configuration」。

### 4. Vue3 的 Composition API 和 Options API 有什么区别？setup 是什么时候执行的？为什么要用组合函数？

**这是什么**

Vue 组件是页面上的一块独立界面，里面既有展示用的数据，也有修改这些数据的方法，还有「页面挂载后要请求列表」这类生命周期动作。组织这些代码，Vue 提供过两套主要写法。

**Options API** 是按选项类型来分组的写法：数据放在 `data`，方法放在 `methods`，计算属性放在 `computed`，侦听放在 `watch`，进入页面后要做的事放在 `created` 或 `mounted`。一个组件就是一个选项对象。它的好处是位置固定，入门时很好找；代价是同一个业务功能的代码会被拆到好几个选项里。例如「订单列表」的数据、请求方法、加载状态，可能分别出现在 `data`、`methods` 和 `mounted` 里，中间还夹着别的功能。

**Composition API** 是按功能来组织的写法。你在 `setup` 函数，或 `<script setup>` 里，用 `ref`、`reactive` 声明状态，用普通函数写逻辑，再用 `onMounted` 这类函数注册生命周期。同一个功能的状态、方法和副作用可以放在一起，也可以再抽到一个普通函数里，拿到别的组件里复用。这个被抽出去的函数，习惯上叫**组合函数**（composable），名字通常以 `use` 开头，例如 `useOrderList`。

`ref` 和 `reactive` 第 1 周第 5 天已经讲过：它们用来声明响应式数据，也就是数据变了，页面会按规则更新。`ref` 在脚本里要用 `.value` 读写，在模板里会自动解开；`reactive` 是把一个对象变成响应式对象。今天不再把响应式原理从头讲一遍，只把两套 API 的组织方式和 `setup` 的时机讲清楚。

**为什么需要弄清这件事**

面试官问 Composition API，通常不是要你否定 Options API，而是看你能不能说清：代码为什么按功能而不是按选项类型来摆；`setup` 在生命周期里处于什么位置，为什么里面没有熟悉的 `this`；组合函数和以前的 mixin 有什么不同，怎样避免「同名数据被悄悄合并」。两年经验还要能说清边界：不是所有小组件都必须改写成 Composition API，也不是把逻辑丢进 `setup` 就自动更好维护。

**具体按什么顺序发生**

先看 `<script setup>` 这一套现在最常见的写法。输入是：组件进入页面后要拉订单列表，列表和加载状态来自组合函数 `useOrderList`。

```js
// useOrderList.js
import { ref } from "vue";

export function useOrderList() {
  const orders = ref([]);
  const loading = ref(false);

  async function fetchOrders() {
    loading.value = true;
    try {
      const result = await api.getOrders();
      orders.value = result;
    } finally {
      loading.value = false;
    }
  }

  return { orders, loading, fetchOrders };
}
```

```vue
<script setup>
import { onMounted } from "vue";
import { useOrderList } from "./useOrderList";

const { orders, loading, fetchOrders } = useOrderList();

onMounted(() => {
  fetchOrders();
});
</script>

<template>
  <div v-if="loading">加载中</div>
  <ul v-else>
    <li v-for="item in orders" :key="item.id">{{ item.title }}</li>
  </ul>
</template>
```

执行顺序可以按下面理解：

1. 组件被创建时，先执行 `setup`。`<script setup>` 里的顶层代码，就是在 `setup` 阶段执行的。这一步发生在实例完全准备好之前，也早于 Options API 里的 `beforeCreate` 和 `created`。所以这里没有可用的 `this`，不能写成 `this.orders`，也不能指望在 `setup` 里读取一个稍后才挂到实例上的选项。
2. `useOrderList()` 被同步调用，创建 `orders`、`loading` 两个 `ref`，以及 `fetchOrders` 方法，并把它们返回给组件。组合函数必须在 `setup` 的同步流程里调用，这样它才能和当前这个组件实例正确地关联起来，生命周期钩子也才能注册到这个组件上。
3. `onMounted(...)` 只是先登记：「等页面挂载完成后再拉列表」，登记时还不会真正发请求。
4. `setup` 返回的绑定（在 `<script setup>` 里就是顶层变量）会暴露给模板。模板里写 `loading`、`orders` 时会自动解开 `ref`，不必写 `.value`。
5. 组件挂载完成后，`onMounted` 里的回调执行，`fetchOrders()` 被调用。输入是一次列表接口请求；执行中 `loading.value` 先变为 `true`，模板显示「加载中」；请求结束后把返回数组赋给 `orders.value`，并把 `loading.value` 改回 `false`。输出是列表渲染出来，加载提示消失。

如果同样的功能用 Options API 来写，数据会在 `data()` 里声明，请求方法放进 `methods`，发请求放进 `mounted`。运行结果可以一样，但「列表」这件事被拆到三个选项中。当页面再叠上导出、筛选、分页时，Options API 会按类型继续拆，Composition API 则更适合再抽 `useOrderExport`、`useOrderFilter`，每个函数内部自己管理状态。

**对比和边界**

- **两套 API 可以共存，不是谁淘汰谁**：Vue3 仍然支持 Options API。简单展示组件用 Options API 完全合理。新的、逻辑较多的页面更适合 Composition API，也更方便用 TypeScript 给返回值标类型。面试时不要说「Options API 已经不能用了」。
- **`setup` 里没有 `this`，这是时机决定的，不是漏写**：它执行得太早，组件实例还没有按 Options API 的方式把 `data`、`methods` 挂到 `this` 上。需要 `props`、`emit` 时，在 `setup(props, { emit })` 里用参数，或在 `<script setup>` 里用 `defineProps`、`defineEmits`。第 2 周第 1 天讲过的组件通信，在 Composition API 里同样适用，只是写法不同。
- **组合函数和 mixin 的关键差别是「来源是否明确」**：mixin 会把字段和方法合并进组件，两个 mixin 都声明了 `loading` 或都写了 `mounted`，冲突和执行顺序会变得隐晦。组合函数返回的是普通对象，你在组件里看到的 `loading` 来自哪一次 `useXxx()` 调用是显式的；即使两个组合函数都内部叫 `loading`，你也可以在解构时改名。
- **组合函数要在 `setup` 同步阶段调用**：不要放到按钮点击回调里再 `useOrderList()`，也不要放到 `await` 之后再调用——`await` 会让后面的代码离开当前同步上下文，当前组件实例可能已经对不上，生命周期钩子也会注册失败或注册错地方。需要的话，先同步调用组合函数拿到方法，再在 `async` 函数里调用这些方法。
- **模板会解开 `ref`，脚本不会**：在 `<script setup>` 里写 `orders.value = result`，在模板里写 `v-for="item in orders"`。如果把 `ref` 赋给普通变量后再在脚本里改这个普通变量，响应式会断开。对 `reactive` 对象做解构时，也要用 `toRefs` 或保持通过对象访问，第 1 周第 5 天的边界在这里仍然成立。
- **生命周期钩子变成了函数，可以在组合函数内部注册**：`onMounted`、`onUnmounted` 写在 `useOrderList` 里是允许的，这样订阅和取消订阅可以和状态放在一起。但每个组合函数都自己打接口、都在 `onMounted` 里请求时，要注意重复请求和组件卸载后还在 `set` 状态的问题，该取消的请求要在 `onUnmounted` 里收掉。
- **`<script setup>` 是 `setup` 的语法糖，不是另一套运行时**：顶层的 import、变量、函数会自动暴露给模板；对父组件来说，它默认是封闭的，内部辅助函数不会自动变成可被父组件调用的公开方法。需要向父组件暴露方法时，用 `defineExpose`。不要以为写了 `<script setup>` 就没有 `setup` 这个阶段了，时机规则是一样的。

**教学示例：把筛选、分页、导出都堆在 Options API 里，两个 mixin 的 loading 互相覆盖，导出时列表转圈状态错乱**

一个教学示例是：订单页最初用 Options API 写，后来陆续加入筛选、分页和导出。`data`、`methods`、`mounted` 里交错着三套逻辑，改筛选条件时要在三个地方跳来跳去。有人为了复用，把列表和导出分别做成 mixin 混入同一组件，两边都声明了 `loading`，还都在 `mounted` 里请求。某次只想导出当前筛选结果，页面上的列表加载圈却被导出过程改掉，或者反过来，列表刷新时导出按钮的状态被覆盖。问题不是网络慢，而是 mixin 把同名状态合并进了同一个组件实例，来源看不出来。

处理顺序是：先在组件里搜 `loading` 的读写，确认有两处来源在改同一个字段；把列表和导出分别改成 `useOrderList` 和 `useOrderExport` 两个组合函数，在 `<script setup>` 里同步调用，解构时必要时改名，例如 `listLoading` 和 `exportLoading`；把各自的请求放到对应函数返回的方法里，由 `onMounted` 或按钮点击去调用，而不是在点击回调里再去调用组合函数本身。改完后分别验证：进入页面只拉列表、点导出只走导出、两套加载状态互不影响。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> Options API 按 data、methods、生命周期这类选项类型组织代码；Composition API 按功能把状态、方法和副作用放在一起，setup 或 script setup 在 beforeCreate 之前执行，这里没有 this。复用时优先写 useXxx 组合函数，在 setup 的同步阶段调用，返回值在组件里显式解构，这比 mixin 更不容易发生同名覆盖。两套 API 可以共存，小组件继续用 Options API 没有问题。两年经验要能讲清 setup 的时机、为什么组合函数不能放到 await 或点击回调里再调用，并能把一个混杂的列表页拆成两三个组合函数来口述。

---

今天是第 5 周第 4 天，继续做综合错题与高频题轮换。动手练习放在本机或一次性的测试环境里做，不要对着生产进程频繁打线程转储，也不要对生产库做无索引的大表 JOIN 试验。

可以先写一个两把锁获取顺序相反的小例子，开两个线程让它卡住，再用 `jps` 找到进程号，用 `jstack` 或 `jcmd 进程号 Thread.print` 看死锁报告；然后改成按固定顺序加锁，确认转储里不再出现这个环。接着在测试库准备订单表和用户表，给关联列补或不补索引，用 `EXPLAIN` 看驱动表、`type`、`key` 和 `rows`，体会「过滤后的小结果集做驱动表、被驱动表走索引」和「被驱动表全表扫描」差在哪里。然后把一个 `@Bean` 依赖另一个 `@Bean` 的配置，分别放进 `@Configuration`、`@Component` 和 `@Configuration(proxyBeanMethods = false)` 里，比较方法互调与参数注入拿到的是不是同一个对象。最后把一个列表页的查询和导出拆成两个 `useXxx` 组合函数，对照 Options API 和 mixin，确认 `setup` 里没有 `this`、模板里 `ref` 不必写 `.value`，以及组合函数只在 `setup` 同步阶段调用。

如果昨天的锁升级、行锁、v-model 或 ENTRYPOINT，还有四周里讲过但自己复述还不顺的题目，也可以夹在今天的练习后面，按时间线再讲一遍。
