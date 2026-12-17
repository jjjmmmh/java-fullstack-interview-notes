# 2026-12-03 第 5 周第 2 天：并发工具、金额精度、FactoryBean、TCP 握手

今天是 **12 月 3 日，第 5 周第 2 天**。从 11 月 4 日开始的四周冲刺已经在 12 月 1 日收束，按计划从昨天起改为综合错题与高频题轮换：不再围着当周一个专题加码，而是从 Java、JVM、MySQL、Redis、Spring、Vue、Linux、Docker 这些已经铺过的方向里，抽出还没单独讲透、但面试里很常见的题，并避开最近两天刚讲过的原题。昨天是四种引用、InnoDB 的 Buffer Pool、Redis 的单线程模型，以及防抖节流和幂等的分工，今天不再继续沿引用、缓冲池和 Redis 线程模型往下堆。四道题分别是：多个线程怎样用 CountDownLatch、CyclicBarrier、Semaphore 配合；金额为什么不能用 FLOAT，DECIMAL 和 Java 里的 BigDecimal 要怎么用；Spring 里名字很像的 BeanFactory 和 FactoryBean 到底是谁；以及 TCP 建立和关闭连接时发生了什么，TIME_WAIT 和 CLOSE_WAIT 分别说明什么。

以下案例都是**教学示例**，用来理解问题，不是核实过的事故，也不要直接当作自己的项目经历。

### 1. CountDownLatch、CyclicBarrier、Semaphore 分别解决什么问题？能不能互相替代？

**这是什么**

先把会反复出现的词说清楚。

普通程序里，代码默认是一条线往下走的：上一行做完，再做下一行。如果一件事要同时做好几份，例如三个分片各自统计、最多只允许 5 个线程去调外部接口，单靠一条线会很慢，或者会把下游打满。这时会用到**线程**：同一进程里可以同时推进的多条执行路径。第 1 周讲过，线程之间如果要安全地改同一份数据，常常要用锁；但今天这三样工具，主要不是为了「保护同一份数据不被同时改坏」，而是为了**配合**：让某些线程在某个点上停下来等，或者限制同一时刻能进去做事的线程数量。

它们都在 `java.util.concurrent` 这个包里，也就是 Java 提供的、专门用来做线程配合的工具集合。三个工具解决的是三种不同的等待关系，不要当成同一个东西的三个名字。

- **CountDownLatch**（倒计时门闩）：一开始设定一个数字，比如 3。每有一个线程把分内的事做完，就调用一次 `countDown()`，把数字减一。另外一些线程可以调用 `await()`，在门口等着：数字还没减到 0，就一直等；减到 0 了，门口打开，所有正在等的线程继续往下走。这个门闩**只能用一轮**，数字到 0 之后不会自动恢复，也没有重置成 3 再来一次的方法。
- **CyclicBarrier**（循环屏障）：也是设定一个人数，比如 3。和门闩不同的是，这 3 个线程是**彼此等彼此**：谁先跑到约定地点，谁就在屏障前等着，直到最后一个人也到了，屏障才打开，大家一起出发。打开之后，这个屏障可以再进入下一轮，所以叫「循环」。还可以附带一个收尾动作：最后那个人到达时，先由它执行这段收尾（例如把三份结果合并），然后再放行。
- **Semaphore**（信号量）：它手里有若干张「许可证」。线程要进入受限的那一段代码，必须先 `acquire()` 拿到一张许可证；用完后 `release()` 还回去。许可证只有 3 张时，同一时刻最多 3 个线程能进入。它管的是**并发数量**，不是「所有人到齐再出发」。

**为什么需要弄清这件事**

面试里问这三者，很少是让你背英文单词，而是看你能不能说清楚：谁在等谁、能不能重复用、线程中途失败时会发生什么。如果只会说「都是用来等待的」，很难落到真实代码里。

把它们用错，常见后果很具体：该一轮一批的导出任务，第二小时直接跳过等待；某个分片线程抛了异常却忘了减计数，主线程一直挂在 `await()` 上；本该限制下游调用数量的信号量，在异常分支里没归还许可证，过一会儿所有请求都卡死。第 1 周第 5 天的线程池解决的是「任务交给哪些线程执行」，这三样解决的是「这些线程在哪个点同步、同一时刻允许多少个进去」。它们经常和线程池一起出现，但不是同一件事。

还要记住边界：这些都是**同一个 Java 进程内部**的配合工具。多个服务实例之间的等待和限流，不能靠进程里的一个 `Semaphore` 对象，那要用分布式锁、消息队列或专门的限流组件。第 2 周和第 3 周讲过那些跨进程的做法。

**具体按什么顺序发生**

先看门闩：主线程要等 3 个分片都算完，再汇总。

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class LatchDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch latch = new CountDownLatch(3);
        ExecutorService pool = Executors.newFixedThreadPool(3);
        for (int i = 1; i <= 3; i++) {
            final int shard = i;
            pool.submit(() -> {
                try {
                    System.out.println("分片 " + shard + " 开始");
                    // 这里是分片自己的统计，可能成功也可能抛异常
                } finally {
                    latch.countDown();
                }
            });
        }
        latch.await();
        System.out.println("三个分片都到齐，开始汇总");
        pool.shutdown();
    }
}
```

输入是「有 3 个分片要算，主线程必须等它们都结束」。执行顺序是：

1. 先构造门闩，内部计数为 3。
2. 三个任务被提交到线程池后，各自开始做事。谁先做完并不固定。
3. 关键行是 `finally` 里的 `latch.countDown()`：无论分片成功还是抛异常，都必须减一次计数。少减一次，`await()` 就可能永远等下去。
4. 主线程执行 `latch.await()`。计数还大于 0 时，它会在这里阻塞，也就是暂停往下走，把 CPU 让出来，而不是用死循环空转。
5. 第三次 `countDown()` 把计数减到 0 之后，门打开，`await()` 返回。输出是先看到三个「分片开始」（顺序不一定是 1、2、3），最后看到「开始汇总」。

如果改成 `latch.await(5, TimeUnit.SECONDS)`，5 秒还没减到 0，这个方法会返回 `false`，主线程可以走超时分支，而不是一直挂着。返回 `false` 只表示「这轮没等齐」，并不自动取消还在跑的分片，后面仍要自己处理残留任务。

再看屏障：三个分片不仅要各自算完，还要在合并点对齐，并且这一套每个周期都会再来一次。

```java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class BarrierDemo {
    public static void main(String[] args) {
        CyclicBarrier barrier = new CyclicBarrier(3, () -> {
            System.out.println("三份结果到齐，先合并，再进入下一轮");
        });
        ExecutorService pool = Executors.newFixedThreadPool(3);
        for (int i = 1; i <= 3; i++) {
            final int shard = i;
            pool.submit(() -> {
                try {
                    System.out.println("分片 " + shard + " 算完，在屏障前等待");
                    barrier.await();
                    System.out.println("分片 " + shard + " 通过屏障");
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
            });
        }
        pool.shutdown();
    }
}
```

输入是「3 个线程必须在同一个点汇合」。执行顺序是：先到的线程在 `barrier.await()` 进入等待；最后那个到达的线程先执行构造时传入的合并动作，再放行所有人。输出上，三句「在屏障前等待」会出现在「先合并」之前，「通过屏障」会出现在合并之后。如果这 3 个线程还要做第二轮，它们再次调用 `await()` 即可，不必新建一个屏障。

最后看信号量：同一时刻只允许 2 个线程去调一个容易被打满的外部接口。

```java
import java.util.concurrent.Semaphore;

public class SemaphoreDemo {
    private final Semaphore permits = new Semaphore(2);

    public String query(String id) throws InterruptedException {
        permits.acquire();
        try {
            return callRemote(id);
        } finally {
            permits.release();
        }
    }

    private String callRemote(String id) {
        return "ok-" + id;
    }
}
```

输入是多次并发调用 `query`。执行顺序是：前两个调用能立刻拿到许可证，进入 `callRemote`；第三个在 `acquire()` 处等待，直到前面有人走到 `finally` 里归还。关键行仍然是 `finally` 里的 `release()`：远程调用抛异常时，如果不还许可证，可用数量会永久变少，到最后谁都进不去。输出是每次成功调用都能拿到 `ok-编号`，同时真正并发打到对端的数量不会超过 2。

**对比和边界**

- **等的对象不同**：门闩通常是「一个人或几个人等另一批人做完」；屏障是「这一批人彼此等齐」；信号量是「同时最多几个人进入」，并不要求所有人到齐。
- **能不能重复用**：门闩到 0 之后就结束了，第二轮必须新建一个。屏障一轮结束后可以接着用。信号量则是许可证不断借出和归还，本来就为了长期使用。
- **失败时的表现很不一样**：门闩少一次 `countDown()`，等待方可能永远阻塞，所以必须放在 `finally` 里。屏障里只要有一个线程在等待中被打断、超时或自己失败离开，屏障可能进入损坏状态，其他还在 `await()` 的线程会收到 `BrokenBarrierException`，不是静静等到天荒地老就自动好。损坏之后通常要 `reset()` 或新建一个屏障，不能指望它自己恢复。
- **信号量不是锁的替代品**：许可证可以被别的线程归还，也可以一次申请多张；它不自带「同一线程可重入」的约定。用 `new Semaphore(1)` 去模拟互斥时，同一线程如果连续 `acquire()` 两次而中间没有 `release()`，会自己把自己卡住。需要可重入互斥时，应回到第 1 周第 3 天的 `synchronized` 或 `ReentrantLock`。
- **公平与吞吐**：信号量可以改成公平模式，让等待最久的线程优先拿到许可证，减少饿死，但会牺牲一些吞吐。默认往往是非公平的。面试时可以说出这个取舍，不必把公平当成默认必开。
- **超时和中断**：`await()`、`acquire()` 都可以响应中断，也可以用带超时的版本。选了超时，就要写清楚超时之后怎么办：记录失败、取消剩余任务、或触发降级，而不是忽略返回值继续当成功。
- **不要用睡眠代替等待**：`Thread.sleep(1000)` 只是估计「大概做完了」，慢了会提前汇总，快了又白白浪费时间。该用门闩或屏障的地方，不要靠拍脑袋睡一会儿。
- **它们管不到别的进程**：两个 Spring Boot 实例里各有一份自己的 `Semaphore(5)`，加起来仍然可能是 10 个并发打到下游。跨实例限流要另做。
- **还有一个更灵活的 `Phaser`**：它可以在运行中调整参与人数，属于同一类问题的进阶工具。两年经验先把前面三个讲清楚即可，提到它说明你知道还有扩展，但不需要把它当成默认选项。

**教学示例：小时批处理误把门闩复用到第二轮，直接跳过等待；外部接口限流在异常分支没有归还许可证，过一段时间全部请求卡住**

一个教学示例是：每个整点要把用户数据按三个分片并行统计，再生成一份报表。第一版用 `CountDownLatch(3)`，测试整点跑一次是对的。后来改成进程常驻、每个整点跑一轮，却把同一个门闩对象留到了第二小时。第一轮结束时计数已经是 0，第二轮的 `await()` 会马上返回，汇总线程可能在分片还没开始时就去读结果，报表是空的或只是上一轮的残留。处理顺序是：先确认这是「每轮一次性的等待」，每一轮都 `new CountDownLatch(3)`，并保证每个分片在 `finally` 里 `countDown()`；如果业务本来就是「同一组线程每个周期都要对齐」，应改用 `CyclicBarrier`，而不是强行复用门闩。

另一个教学示例是：下游支付查询接口有并发上限，服务里用 `Semaphore(5)` 做保护。正常路径是申请、查询、归还。有一次查询超时抛了异常，异常分支直接返回错误，没有 `release()`。这种请求出现几次之后，可用许可证逐渐变成 0，新请求全部堵在 `acquire()`，看起来像系统挂了，其实是许可证漏光了。处理顺序是：用 `try/finally` 保证归还；再给 `acquire` 加上超时，避免无限堆积；同时打出当前剩余许可证数量，便于判断是下游变慢，还是许可证被漏掉。不要一看到卡住就先加大信号量，那会把真正的泄漏暂时盖住，并可能把下游打得更狠。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> CountDownLatch 是一次性倒计时，适合「主线程等若干工作线程做完」；CyclicBarrier 是一组线程互相等待、并且可以进入下一轮，适合分阶段对齐；Semaphore 用许可证限制同一时刻进入的数量，适合保护有限的下游能力。三者都不能当成分布式协调手段。落地时要把 `countDown()` 和 `release()` 放在 `finally` 里，并明确超时之后怎么办。两年经验要能讲出「谁在等谁、能不能复用、失败会把其他人置于什么状态」，不要只回答「都是用来做线程同步的」。

### 2. 为什么金额不能用 FLOAT 或 DOUBLE 存储？DECIMAL 和 BigDecimal 要怎么用才精确？

**这是什么**

金额就是「这个账户有多少钱、这件商品多少元」。人在账本上用的是十进制：元下面还有分，例如 0.10 元、0.01 元。计算机里常见的 `FLOAT` 和 `DOUBLE`，却不是按十进制的「每一位小数都精确放下」来存的。

先解释这几类表示法。

- **二进制浮点数**（也就是 Java 里的 `float`、`double`，以及 MySQL 里的 `FLOAT`、`DOUBLE`）：它按国际标准把一个数拆成「符号、指数、尾数」三段，用二进制去逼近这个值。它的优点是范围大、计算快，适合科学计算、距离、权重这类「允许有很小误差」的量。代价是：很多在十进制里看起来很简单的小数，例如 0.1，在二进制里无法被精确表示，只能存一个非常接近的值。
- **定点数**（MySQL 里的 `DECIMAL`，也叫 `NUMERIC`，两者在 MySQL 里是同义词）：它按十进制数字本身来存，并事先约定总共几位、小数点后几位。例如 `DECIMAL(12, 2)` 表示这个数一共 12 位数字，其中小数点后 2 位，也就是整数部分最多 10 位，小数部分精确到分。它适合金额、费率里必须对得上账的值。
- **BigDecimal**：这是 Java 里用来做任意精度十进制运算的类。数据库用 `DECIMAL` 存，并不自动等于 Java 程序里也精确。如果 Java 这边仍用 `double` 算完再写入，或者用错误的方式构造 `BigDecimal`，误差在进入数据库之前就已经产生了。

**为什么需要弄清这件事**

面试里问「金额为什么不用 FLOAT」，不是让你贬低浮点数，而是看你是否知道：金额的比较、累加、对账，依赖的是十进制上的精确，不是「差不多等于」。差出 0.000000000000004 这种看起来很小的数，累加成千上万次以后，分账、退款和对账就会对不上。

另一个容易忽略的点是：即使数据库列已经改成 `DECIMAL`，Java 里 `new BigDecimal(0.1)` 仍然是错的，因为传入的 0.1 已经是一个被近似过的 `double`，构造时只是把这个已经不精确的值原样展开。正确做法是从字符串或整数最小货币单位来构造。

**具体按什么顺序发生**

先看浮点数为什么会对不上。

```java
public class FloatMoneyDemo {
    public static void main(String[] args) {
        System.out.println(0.1 + 0.2);
        System.out.println(0.1 + 0.2 == 0.3);

        System.out.println(new java.math.BigDecimal(0.1));
        System.out.println(new java.math.BigDecimal("0.1"));
        System.out.println(new java.math.BigDecimal("0.1")
                .add(new java.math.BigDecimal("0.2")));
    }
}
```

输入是字面上的 0.1、0.2、0.3。执行顺序是：

1. `0.1 + 0.2` 按 `double` 相加。这两个字面量在二进制里都不是精确的 0.1 和 0.2，相加结果通常会打印成 `0.30000000000000004`，而不是你在账本上写的 0.3。
2. 关键行是 `0.1 + 0.2 == 0.3`：两边都是近似值，比较结果是 `false`。如果用这种比较去判断「支付金额是否刚好等于订单金额」，就会出现偶发的不相等。
3. `new BigDecimal(0.1)` 接收的是已经近似过的 `double`，打印出来会是一长串接近 0.1、但并不等于 0.1 的数字。
4. `new BigDecimal("0.1")` 按十进制文本来构造，表示的就是精确的 0.1。再和 `"0.2"` 相加，输出是精确的 `0.3`。

所以正确的顺序是：金额在进入程序时就用文本、整数分，或从数据库以 `BigDecimal` 取出；计算过程中只用 `BigDecimal` 的加减乘除，并在约定的那一位上按照确定的舍入规则收口；最后写入 `DECIMAL` 列。不要在中间先转成 `double` 再转回来。

数据库侧可以这样约定：

```sql
CREATE TABLE account_balance (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(12, 2) NOT NULL
);

INSERT INTO account_balance (id, balance) VALUES (1, 0.10);
INSERT INTO account_balance (id, balance) VALUES (2, 0.20);

SELECT id, balance, balance = 0.30 AS eq_amount
FROM account_balance
WHERE id IN (1, 2);

SELECT SUM(balance) AS total FROM account_balance;
```

输入是两笔精确到分的金额 0.10 和 0.20。执行顺序是：建表时用 `DECIMAL(12, 2)` 明确「精确到分、整数部分留够位数」；插入时写入十进制值；查询总和时，`SUM(balance)` 仍按定点数累加，得到 0.30，而不是一个接近 0.3 的浮点值。如果这里把列定义成 `FLOAT`，插入、求和、再和 0.30 比较，就可能出现「明明应该相等，却选不出来」的情况。

在 Java 里做加法和保留两位时，也要把规则写明白：

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalMoneyDemo {
    public static void main(String[] args) {
        BigDecimal price = new BigDecimal("0.10");
        BigDecimal qty = new BigDecimal("3");
        BigDecimal total = price.multiply(qty).setScale(2, RoundingMode.HALF_UP);
        System.out.println(total);

        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");
        System.out.println(a.equals(b));
        System.out.println(a.compareTo(b) == 0);
    }
}
```

输入是单价 0.10 元、数量 3。执行顺序是：先精确相乘得到 0.30，再用 `setScale(2, RoundingMode.HALF_UP)` 按「四舍五入到分」收口。输出 `total` 是 `0.30`。后面两行是另一个关键点：`equals` 会把小数位数也算进是否相等，`1.0` 和 `1.00` 的 `equals` 是 `false`；比较金额是否相等应当用 `compareTo`，它只比较数值，这里结果是 0，表示相等。

还要注意：`BigDecimal` 的对象是不可变的。`add`、`multiply`、`setScale` 都会返回一个新对象，不会改原来那个。写成 `total.add(delta)` 却不把返回值接住，`total` 其实没变。这和字符串不能靠 `s.replace(...)` 而不赋值是同一类疏忽。

**对比和边界**

- **FLOAT / DOUBLE 适合允许近似的量，不适合账**：距离、温度、某些权重可以用；余额、单价、支付金额、积分里要兑换成钱的值，不要用。
- **DECIMAL(M, D) 里的 M 是总位数，D 是小数位数**：`DECIMAL(12, 2)` 不是「整数 12 位再加 2 位小数」。M 最大 65，D 不能大于 M。位数要按业务最大值留余量，例如总金额可能到百亿，就要把整数部分留够，不能随手写一个看起来差不多的长度。
- **费率不一定是两位小数**：金额常精确到分，但折扣率、汇率可能要 4 位、6 位甚至更多。不要把所有数字列都做成 `(10, 2)`。
- **另一种精确做法是用整数存「分」**：列用 `BIGINT`，单位是分，100 表示 1.00 元。这样加减速算都是整数。展示给用户时再格式化成元。两种做法都可以，关键是全链路统一单位，不要有的接口用元、有的用分，中间再拿 `double` 除以 100。
- **舍入规则要事先约定**：常见的是 `HALF_UP`（四舍五入）。还有银行常用的 `HALF_EVEN`（四舍六入，五看最近的偶数）。同一笔费用在「每一步都四舍五入」和「最后一步再收口」之间，结果可能差 1 分。面试时要能说出：规则必须在价格计算、分账、退款之间保持一致，而不是每个方法自己选一种。
- **不要混用类型做表达式**：SQL 里把 `DECIMAL` 和 `FLOAT` 放在一起运算，可能把精确值先变成近似值。Java 里 `bigDecimal.doubleValue()` 再参与计算，也会把前面的精确丢掉。
- **除法会除不尽**：`1.00 / 3` 在十进制里也除不尽。必须明确保留几位、余数给谁。例如 1 元分给 3 个人，常见做法是两个人分到 0.33，最后一个人分到 0.34，保证总和仍是 1.00。
- **从数据库取值要用 `BigDecimal`**：JDBC 里对 `DECIMAL` 列应使用 `getBigDecimal`，不要 `getDouble`。ORM 映射也要确认实体字段不是 `Double`。
- **展示和存储分开**：界面上可以显示 `¥1.00`，存储和比较仍用精确值和约定单位。不要靠把 `double` 格式化成两位小数来「修掉」误差，那只是把错误暂时藏住。

**教学示例：单价 0.10 元买 3 件，用 double 累加后和订单应付对不上；账户余额列用了 FLOAT，对账时总差几分钱**

一个教学示例是：商品单价 0.10 元，用户买 3 件，应付 0.30 元。下单代码用 `double` 做 `0.10 * 3`，再把结果和应付金额比较，偶发出现「不相等」，支付被拒绝，或反过来被当成金额异常。有的实现还写成 `new BigDecimal(priceDouble)`，看起来已经用了 `BigDecimal`，实际上误差在构造前就进了对象。处理顺序是：单价从一开始就用字符串或 `DECIMAL` 对应的 `BigDecimal` 表示；数量用整数；金额相乘后按约定保留到分；比较时用 `compareTo`，不要用 `equals`，更不要退回 `double` 做 `==`。

另一个教学示例是：账户余额列早期用 `FLOAT` 存储，平时看两位小数似乎正常。运行一段时间后，大量小额入账和退款累积，财务导出的总分和流水加总差了几分钱，而且差多少会随时间和数据量变化，很难用「某一笔写错了」解释。处理顺序是：把金额列迁到 `DECIMAL`，历史数据按确定规则落成到分；对账改成用定点数或整数分求和；同时排查 Java 和报表里是否还有 `float`/`double` 计算。不要只在报表层把数字四舍五入到两位来让两边「看起来相等」。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> 金额不要用 FLOAT 或 DOUBLE，因为它们按二进制近似表示，0.1 这类十进制小数往往无法精确存储，累加和比较都会对不上账。数据库用 DECIMAL 并明确总位数和小数位数，Java 里用 BigDecimal，而且要用字符串或整数来构造，不要 `new BigDecimal(0.1)`，也不要丢掉加减乘的返回值。比较金额用 `compareTo`，加减乘除后按统一的舍入规则收口到分，或者全链路用整数分存储。两年经验要能讲清「误差在哪一步产生、为什么改了数据库类型还可能不精确」，不要只说一句「浮点数不精确」。

### 3. Spring 里的 BeanFactory 和 FactoryBean 有什么区别？为什么 `getBean("x")` 拿到的可能不是那个工厂本身？

**这是什么**

先把两个名字拆开。它们只差一个词序，面试里也最容易被混成同一个东西。

**Bean** 在 Spring 里就是「交给容器创建、保管、按需要注入给别人用的对象」。例如一个订单服务、一个数据源、一份配置对象。你通常不会在业务代码里到处 `new` 它们，而是让 Spring 在启动时把它们准备好。

**BeanFactory**（Bean 工厂）是 Spring 容器最基本的那套接口，可以把它理解成「保管所有 Bean 的仓库和制造车间」。常见方法是按名字或按类型取出一个 Bean，例如 `getBean("orderService")`。我们日常使用的 **ApplicationContext**（应用上下文）也是一种容器，它在 BeanFactory 的能力之上，还增加了配置文件加载、事件发布、国际化、统一的资源读取，以及更完整的启动和关闭过程。大多数 Spring Boot 项目里，你接触到的容器其实是 ApplicationContext，它内部仍然有一个 BeanFactory 在负责真正的创建和获取。

**FactoryBean**（工厂 Bean）则完全是另一回事：它本身也是容器里的一个 Bean，但它的工作是**生产出另一个对象**。有些对象的创建步骤比较长，例如要读配置、建立连接、生成代理对象，不适合只靠一个简单构造方法完成。于是你（或某个框架）实现 `FactoryBean` 接口，把复杂的创建过程写在 `getObject()` 里。默认情况下，其他代码按这个 Bean 的名字去取时，Spring 返回的是 `getObject()` 生产出来的那个对象，而不是 FactoryBean 自己。

可以记住一句：BeanFactory 是容器，FactoryBean 是容器里一种特殊的 Bean，它的职责是制造别的对象。

**为什么需要弄清这件事**

这两个词经常在同一场面试里连续出现，就是为了看你有没有把「容器」和「容器里的工厂对象」分开。说错方向，后面关于注入、启动和 MyBatis 的 `SqlSessionFactory` 也很难讲顺。

它还有一个非常具体的使用后果：你以为取到的是工厂，可以对它做配置或排查，实际拿到的却是工厂已经生产好的产品；或者反过来，你想注入产品，却不小心按工厂类型去取。名字前面的 `&` 前缀，就是 Spring 用来「请把工厂本身给我，而不是产品」的约定。

另外，现在很多项目会用 `@Bean` 方法来创建复杂对象，不再自己写一个 FactoryBean 类。但这不等于 FactoryBean 过时了：MyBatis 与 Spring 的整合、一部分中间件的 starter，仍然在内部使用它。两年经验要能认出它，而不是只会背定义。

**具体按什么顺序发生**

下面用一个刻意写小的例子说明容器遇到 FactoryBean 时按什么顺序做事。它不是生产级写法，只用来把机制走一遍。

```java
import org.springframework.beans.factory.FactoryBean;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

class ThirdPartyClient {
    private final int timeoutMs;
    ThirdPartyClient(int timeoutMs) {
        this.timeoutMs = timeoutMs;
        System.out.println("产品 ThirdPartyClient 被创建，超时 " + timeoutMs);
    }
    int timeoutMs() { return timeoutMs; }
}

class ThirdPartyClientFactoryBean implements FactoryBean<ThirdPartyClient> {
    @Override
    public ThirdPartyClient getObject() {
        System.out.println("FactoryBean.getObject() 开始创建产品");
        return new ThirdPartyClient(2000);
    }

    @Override
    public Class<?> getObjectType() {
        return ThirdPartyClient.class;
    }

    @Override
    public boolean isSingleton() {
        return true;
    }
}

@Configuration
class FactoryBeanConfig {
    @Bean(name = "thirdPartyClient")
    public ThirdPartyClientFactoryBean thirdPartyClientFactoryBean() {
        return new ThirdPartyClientFactoryBean();
    }
}

public class FactoryBeanDemo {
    public static void main(String[] args) {
        AnnotationConfigApplicationContext ctx =
                new AnnotationConfigApplicationContext(FactoryBeanConfig.class);
        Object product = ctx.getBean("thirdPartyClient");
        Object factory = ctx.getBean("&thirdPartyClient");
        ThirdPartyClient again = ctx.getBean(ThirdPartyClient.class);
        System.out.println("按名字取到的类型: " + product.getClass().getSimpleName());
        System.out.println("加 & 后取到的类型: " + factory.getClass().getSimpleName());
        System.out.println("两次取到的产品是不是同一个: " + (product == again));
        ctx.close();
    }
}
```

输入是一个名叫 `thirdPartyClient` 的 FactoryBean，以及三次不同的获取方式。执行顺序是：

1. 容器启动时，先把 `ThirdPartyClientFactoryBean` 本身注册为一个 Bean，名字是 `thirdPartyClient`。
2. 因为这是单例且需要对外提供产品，容器会在适当的时机调用 `getObject()`。关键行就是 `getObject()`：真正的 `ThirdPartyClient` 在这里被 new 出来，超时时间等初始化也在这里完成。
3. `getObjectType()` 告诉容器：按类型查找时，这个名字对应的产品类型是 `ThirdPartyClient`。于是 `getBean(ThirdPartyClient.class)` 能找到它。
4. `isSingleton()` 返回 `true` 时，容器会把产品缓存起来。后面再按名字或按类型取，不会每次都跑一遍 `getObject()`。
5. `getBean("thirdPartyClient")` 返回的是产品。`getBean("&thirdPartyClient")` 里的 `&` 是 Spring 的约定前缀，表示「要工厂本身」。

输出大致是：先看到 `getObject()` 被调用和产品被创建；按名字取到的类型是 `ThirdPartyClient`；加 `&` 后取到的类型是 `ThirdPartyClientFactoryBean`；两次取到的产品是同一个对象。如果把 `isSingleton()` 改成 `false`，每次按产品去取都可能再走一次 `getObject()`，也就不再保证是同一个实例。

日常开发里，你更常遇到的是框架已经写好的 FactoryBean。例如和 MyBatis 整合时，容器里会有一个负责制造 `SqlSessionFactory` 的 FactoryBean。业务代码注入 `SqlSessionFactory` 时，拿到的是产品；只有在排查或需要调用工厂自身方法时，才通过 `&` 或按 `FactoryBean<SqlSessionFactory>` 这种类型去取工厂。

再补一眼 BeanFactory 和 ApplicationContext 在「何时真正创建单例」上的差别：只使用最基础的 BeanFactory 时，很多单例可以等到第一次 `getBean` 才创建；使用 ApplicationContext 时，默认会在启动过程中把单例提前创建好。所以你在 Spring Boot 里看到的是：启动阶段就可能执行 FactoryBean 的 `getObject()`，一个创建很慢或会访问外部系统的工厂，可能把启动时间拉长，甚至在启动期就因为外部依赖没好而失败。这和第 4 周第 5 天讲的启动排查是连着的。

**对比和边界**

- **BeanFactory 是容器，FactoryBean 是一种特殊 Bean**：前者负责保管和取出所有 Bean；后者只负责按自己的规则制造某一个或某一类对象。不要把 FactoryBean 说成「另一种容器」。
- **ApplicationContext 比 BeanFactory 更常用，也更「重」**：它包含 BeanFactory 的取 Bean 能力，并加上事件、资源和默认的单例预创建。面试被问「你们项目用的是哪一个」时，Spring Boot 应用通常是 ApplicationContext。
- **`@Bean` 方法和 FactoryBean 常常能完成同类工作**：现在自己写代码，优先用 `@Bean` 方法把复杂创建过程写清楚，通常更直观。认出 FactoryBean，更多是为了读懂框架和排查注入结果。
- **`&` 前缀只对按名字获取工厂本身有意义**：它是 BeanFactory 约定的前缀，不是某个业务参数。按类型注入 `ThirdPartyClient` 时不需要自己加 `&`。
- **`isSingleton()` 管的是产品，不是工厂自己**：FactoryBean 这个 Bean 本身通常仍是单例；它决定的是 `getObject()` 的结果要不要被容器缓存。误写成每次新建，可能重复建立连接，造成泄漏或耗尽下游资源。
- **生命周期要分两层看**：工厂自己会经历第 2 周第 3 天讲过的 Bean 生命周期；产品的创建发生在 `getObject()`。不要假定产品上的 `@PostConstruct` 会按你给工厂写的那套自动走一遍，产品如何初始化，要看 `getObject()` 里到底做了什么。
- **类型查找依赖 `getObjectType()`**：如果这里返回不准确，按类型注入可能失败，或找到意外的 Bean。
- **创建失败会直接暴露在启动或首次获取时**：`getObject()` 里访问未就绪的外部系统、读不到配置、抛出未处理异常，都会让容器启动失败或第一次注入失败。复杂外部客户端的创建，要考虑延迟、超时和错误信息，不能只在构造方法里默默连一次。

**教学示例：想排查工厂配置，按名字取出的却是产品，转型失败；FactoryBean 误把产品标成非单例，每次注入都新建客户端，连接数被打满**

一个教学示例是：排查第三方客户端的初始化参数时，有人在启动后执行 `getBean("thirdPartyClient")`，并把它强转成自己写的 `ThirdPartyClientFactoryBean`，结果抛出类型转换异常。日志里对象明明已经创建成功，于是被误判成「Bean 名字配错了」。实际顺序是：这个名字默认返回的是 `getObject()` 的产品；要拿工厂本身，应该使用 `getBean("&thirdPartyClient")`，或按 `FactoryBean<ThirdPartyClient>` 的类型去取。处理上，先分清当前要的是产品还是工厂，再决定查找方式。不要一遇到类型不匹配就先改 Bean 名字。

另一个教学示例是：自定义 FactoryBean 封装一个需要握手的客户端，`isSingleton()` 被随手写成 `false`。每个服务类注入这个客户端时都会再走一遍 `getObject()`，每次新建连接。测试单个接口看不出来，上线后连接数持续上涨，下游开始拒绝新连接。处理顺序是：先确认这类客户端在进程里本应共享一个实例，把产品改回单例；再检查关闭过程，避免容器停止时只关掉了其中一部分连接。如果确实需要每次请求一个新对象，那就要同时设计回收和上限，而不是只改一个返回值。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> BeanFactory 是 Spring 最基础的容器接口，负责创建和取出 Bean；ApplicationContext 是我们在 Spring Boot 里实际使用的容器，它建立在 BeanFactory 之上。FactoryBean 则是容器里的一种特殊 Bean，用来封装复杂对象的创建过程。按名字取这个 Bean 时，默认拿到的是 `getObject()` 的产品，想拿工厂本身要在名字前加 `&`。两年经验要把这两个词的词序讲明白，并能结合 MyBatis 的 SqlSessionFactory 或自己写过的工厂，说明单例缓存、类型查找和启动时创建失败会怎样暴露。

### 4. TCP 三次握手和四次挥手是在做什么？TIME_WAIT 和 CLOSE_WAIT 分别说明什么？大量出现时该怎么看？

**这是什么**

两台机器要在网络上可靠地互发字节，最常用的一套约定叫做 **TCP**，全称是传输控制协议。它的特点是：先建立连接，再传数据，传完后还要按规则关闭；发送的内容会带上序号，对方会确认收到了哪些字节，丢失的可以重传。这和「发出去就不管」的方式不同。HTTP 请求、访问 MySQL、访问 Redis，底层很多都是在 TCP 连接上传输的。

要读懂握手和挥手，需要先认识几个标志和状态。

- **连接**：这里不是一根看得见的线，而是两端共同记住的一份约定，包括双方的地址、端口和序号。一条连接通常由四个值确定：本机地址、本机端口、对端地址、对端端口。
- **端口**：同一台机器上用来区分不同连接或不同服务的编号。例如 80、443、3306。
- **SYN**：Synchronize 的缩写，意思是「我想同步序号，请求建立连接」。
- **ACK**：Acknowledgement 的缩写，意思是「我确认收到了」。
- **FIN**：Finish 的缩写，意思是「我这边没有更多数据要发了，准备关闭这个方向」。
- **状态**：连接在每个阶段的名字，例如 `ESTABLISHED` 表示已经建立、可以传数据，`TIME_WAIT` 和 `CLOSE_WAIT` 则是关闭过程中的两种常见状态。在 Linux 上可以用 `ss -ant` 查看。`ss` 是用来查看套接字（也就是连接端点）状态的命令。

**三次握手**是建立连接时的三次交互，目的是让双方都确认：我能发出去，也能收到对方的回应，并且双方的起始序号已经对齐。

**四次挥手**是关闭连接时的四次交互。TCP 连接是全双工的，也就是两个方向可以各自独立传数据。因此关闭时通常是：一方先说「我发完了」，另一方先确认，等自己这边也发完，再发出关闭，对端再确认。

**为什么需要弄清这件事**

面试里画出三次握手，不是为了考绘画，而是为了后面能解释线上很常见的两种现象：机器上出现大量 `TIME_WAIT`，或者出现大量 `CLOSE_WAIT`。这两种状态看起来都和「关闭」有关，处理方式却完全不同。

`TIME_WAIT` 在很多情况下是协议按设计在工作，不一定是程序写错；只有当短连接太多、本机可用端口被占满时，它才会变成故障。`CLOSE_WAIT` 则常常表示：对端已经说发完了，我的程序却还没有把连接关掉。第 3 周第 7 天讲文件描述符耗尽时曾经提到，`CLOSE_WAIT` 很多往往是自己没关连接。今天把这条放到 TCP 关闭过程里看完整，避免只记住一个词，却说不清它是在哪一步停住的。

**具体按什么顺序发生**

先看建立连接。假设浏览器或 Java 客户端要访问一台服务端。

1. 客户端发出 `SYN`，带上自己的起始序号，进入 `SYN_SENT` 状态。意思是：「我想建立连接，这是我这边的序号起点。」
2. 服务端如果接受，就回复 `SYN` 和 `ACK` 放在一起的报文，既确认客户端的请求，也带上服务端自己的起始序号，然后进入 `SYN_RECV` 状态。
3. 客户端再发出 `ACK`，确认服务端的序号。双方进入 `ESTABLISHED`，之后才开始发送 HTTP 请求体、查询语句这些业务数据。

为什么是三次，而不是两次？如果只做两次，一个在网络里延误很久的旧 `SYN` 稍后到达，服务端可能把它当成新连接并预留资源，而客户端其实已经不再需要这条连接。第三次确认让双方都看到「对方是针对我这一轮序号在回应」，旧的、过期的建立请求更不容易单独成立。握手阶段同时也会协商一些传输参数，例如本端一次愿意接收的窗口大小，但面试时先把「双方确认可收可发、序号对齐」讲清楚即可。

再看关闭连接。假设客户端先主动关闭，服务端后关闭。顺序通常是：

1. 客户端发出 `FIN`，表示「我这边不再发送」，并进入 `FIN_WAIT_1`。
2. 服务端立刻用 `ACK` 确认这个 `FIN`，自己进入 `CLOSE_WAIT`。注意：这时服务端**还可以继续发送**自己还没发完的数据，因为只是客户端这个方向先结束了。
3. 服务端程序也调用关闭，发出自己的 `FIN`，进入 `LAST_ACK`，等待最后一次确认。
4. 客户端收到这个 `FIN` 后发出最后一次 `ACK`，并进入 `TIME_WAIT`。服务端收到这个 `ACK` 后进入 `CLOSED`。客户端则在 `TIME_WAIT` 里等待一段时间，再真正释放这条连接的本地记录。

这段等待时间通常是 **2MSL**。MSL 是报文在网络中被允许存在的最长时间，2MSL 就是两倍。Linux 上 `TIME_WAIT` 常见是 60 秒量级。它要完成两件事情：

- 最后那次 `ACK` 如果丢失，对端会重发 `FIN`，本端还能再回一次 `ACK`，避免对端卡在 `LAST_ACK`。
- 让这条连接上可能仍在路上的旧数据包过期，避免很快再用同一组地址和端口建立新连接时，旧数据包被当成新连接的数据。

因此，`TIME_WAIT` 出现在**主动发起关闭的那一方**。谁先发 `FIN`，谁之后更可能进入 `TIME_WAIT`。HTTP 场景里，空闲连接常常由服务端先关掉，于是 `TIME_WAIT` 会出现在服务端；如果客户端每个请求都新建连接并先关闭，`TIME_WAIT` 就会堆在客户端。

可以用下面的命令只读观察，不要在生产上先去改系统参数：

```bash
ss -ant
ss -ant | awk 'NR>1 {c[$1]++} END {for (s in c) print s, c[s]}'
```

输入是当前机器上的 TCP 连接。执行顺序是：`ss -ant` 列出所有 TCP 连接及状态；后面一行按状态计数。输出里你会看到 `ESTAB`、`TIME-WAIT`、`CLOSE-WAIT` 等数量。观察时先分清这些连接是连出去的还是别人连进来的，以及是哪一个进程持有它们，再决定是不是问题。这类查看放在你自己的本机或测试机上做即可。

**对比和边界**

- **TIME_WAIT 和 CLOSE_WAIT 停在不同的位置**：`TIME_WAIT` 是主动关闭方在发出最后一次确认之后，按协议等待 2MSL。`CLOSE_WAIT` 是被动关闭方已经确认了对端的 `FIN`，但自己的应用程序还没有关闭这个连接。前者常常是正常现象，后者更值得先查代码和连接回收。
- **大量 TIME_WAIT 不等于程序一定有缺陷**：短连接很多时，它会成批出现。真正构成故障，通常是可用的本地端口被占满，新连接报 `Cannot assign requested address`，或服务端为大量等待中的连接付出了可观的内存和跟踪成本。优先考虑的是：能否复用连接（HTTP 长连接、连接池、访问数据库和 Redis 时不要每次新建），而不是先去「消灭」`TIME_WAIT`。
- **不要把 `tcp_fin_timeout` 当成 TIME_WAIT 的等待时间**：Linux 里 `tcp_fin_timeout` 影响的是 `FIN_WAIT_2` 的超时，不是 `TIME_WAIT` 的 2MSL。这是面试和排障时很常见的张冠李戴。
- **不要轻易打开已经过时或不安全的「快速回收」**：曾经有过 `tcp_tw_recycle` 这类参数，在经过地址转换的网络里容易造成误伤，新内核中已经移除。`tcp_tw_reuse` 只在特定条件下允许把某些 `TIME_WAIT` 连接用于新的出去的连接，也要先搞清楚场景再评估，不能当成生产上的默认开关。服务端重启时常用的 `SO_REUSEADDR`，解决的是「端口还在 TIME_WAIT 时能否重新绑定」，和「把等待直接关掉」也不是一回事。
- **大量 CLOSE_WAIT 要先查是否漏关**：例如读取 HTTP 响应后没有关闭输入流，异常分支跳过了 `close()`，连接池借出后没有归还，或工作线程卡住导致关连接的代码走不到。它常和第 3 周第 7 天的文件描述符占用一起出现：连接没关，描述符也不会还。把上限调高只能延后爆发，不能代替修复。
- **四次挥手在实际报文里有时看起来像三次**：如果被动方恰好也没有数据要发了，它的 `ACK` 和自己的 `FIN` 可能合并在一个报文里发出。这是实现上的合并，不改变「两个方向各自关闭」的含义。
- **半关闭是允许的**：一方已经 `FIN`，另一方仍可发送剩余数据。文件传输结束前的收尾、代理把一侧先关等场景会用到。不要认为发出 `FIN` 之后整条连接立刻消失。
- **握手没完成也会占资源**：服务端停在 `SYN_RECV` 很多，可能是正常突发，也可能是伪造的 `SYN` 在占用半连接队列。这和已经建立后再关闭的 `TIME_WAIT` 不是同一类问题。
- **观察命令要会读，不要先改内核参数**：`ss -ant`、按状态计数、再结合进程，是安全的第一步。改系统参数、扩大端口范围这类动作，只适合在测试环境验证，并且要清楚改的是哪一个状态的哪一个超时。不要在生产机器上先改这些参数来「试效果」。

**教学示例：每次调用都新建短连接，本机被 TIME_WAIT 占满端口后无法再连出去；接口异常分支没有关闭响应流，CLOSE_WAIT 和打开的文件数一起上涨**

一个教学示例是：对账任务在循环里对下游服务发起 HTTP 调用，每次都新建一条 TCP 连接，用完立刻关闭，没有连接池，也没有复用。任务并发升高后，主动关闭方积累了大量 `TIME_WAIT`，本机可用于新建连接的端口被占满，后续调用失败，错误信息是无法分配地址。处理顺序是：先用 `ss` 确认是 `TIME_WAIT` 而不是 `CLOSE_WAIT`；再看这些连接是否来自频繁的短连接；然后在测试环境给 HTTP 客户端加上连接复用和合理的空闲超时，让同一条连接承载多次请求。不要一上来就在生产修改等待时间相关的系统参数，那既可能解释错对象，也可能掩盖「本应复用连接」的设计问题。

另一个教学示例是：有一个下载接口，成功路径会关闭响应流，超时报错时直接返回，漏掉关闭。运行一段时间后，`ss` 里出现大量 `CLOSE_WAIT`，同时进程打开的文件描述符也在上涨。看起来像「连接没释放」，根因是程序在被动关闭后没有调用关闭，连接一直停在 `CLOSE_WAIT`。处理顺序是：用 `ss` 或带进程信息的查看方式确认是哪一个进程；在代码里用 `try/finally` 或 try-with-resources 保证关闭；先修泄漏，再评估是否需要调整描述符上限。只重启进程会暂时清空这些状态，过一段时间仍会回来。

这些都是教学示例，不是已核实的事故，也不要直接当作自己的项目经历。

**两年经验口径**

> TCP 先用三次握手让双方确认可收可发并对齐起始序号，再用四次挥手分别关闭两个方向。TIME_WAIT 出现在主动关闭方，是为了重发可能丢失的最后一次确认，并让旧数据包过期，通常是协议的正常设计；只有短连接把本地端口占满时才构成故障，优先考虑连接复用而不是关掉等待。CLOSE_WAIT 出现在被动关闭方，通常表示应用还没有关闭连接，应该先查泄漏。两年经验要能把这两种状态停在关闭过程的哪一步讲清楚，并指出 `tcp_fin_timeout` 并不等于 TIME_WAIT 的等待时间。

---

今天是第 5 周第 2 天，继续做综合错题与高频题轮换。动手练习可以在本机或一次性的测试环境里做，不要改生产上的内核参数，也不要对生产数据做压测式的验证。

可以先写三个最小的 Java 例子：用 CountDownLatch 让主线程等三个任务结束，并故意在一个任务的异常路径里去掉 `countDown()`，观察 `await` 的超时；再用 CyclicBarrier 做一轮对齐；最后用 Semaphore(2) 包住一次模拟的远程调用，在 `finally` 里归还许可证，对比漏掉 `release()` 时后续调用会怎样堵住。接着在本机 Java 里打印 `0.1 + 0.2`、`new BigDecimal(0.1)` 和 `new BigDecimal("0.1")` 的差别，并在测试用的 MySQL 里建一张 `DECIMAL(12, 2)` 的表，做一次求和，对照如果改成 `FLOAT` 会怎样比较。然后在示例或测试项目里对同一个 FactoryBean 分别 `getBean("名字")` 和 `getBean("&名字")`，看类型有什么不同。最后用 `ss -ant` 只读查看本机各类 TCP 状态的数量，分清 TIME_WAIT 和 CLOSE_WAIT，不要在生产上去开关复用或回收相关参数。

如果昨天的引用类型、Buffer Pool，或四周里讲过但自己复述还不顺的题目还有印象模糊的地方，也可以夹在今天的练习后面，按时间线再讲一遍。
