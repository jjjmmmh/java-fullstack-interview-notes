# 2026-12-31 第 9 周第 2 天：Comparable 与 Comparator、EXISTS 与 IN、params 与 query、docker exec 与 docker attach

今天是 **12 月 31 日，第 9 周第 2 天**，星期四。四周冲刺已经结束，现在处于「综合错题与高频题轮换」阶段。最近几天的原题先避开：12 月 28 日是浅拷贝与深拷贝、InnoDB 与 MyISAM、响应式解构、@Bean 与 @Component；12 月 29 日是 ArrayList 扩容、UNION 与 UNION ALL、Suspense、缓存预热；12 月 30 日是 Stream、唯一索引与普通索引、事件修饰符、Spring Boot 启动流程。今天换四道索引里还没有单独成题的高频题，覆盖 Java、MySQL、Vue Router 和 Docker：

1. **Java**：`Comparable` 和 `Comparator` 有什么区别？比较结果为什么不能随便用两个整数相减？
2. **MySQL**：`EXISTS` 和 `IN` 有什么区别？`NOT IN` 遇到 NULL 时为什么可能查不到数据？
3. **Vue Router**：路由里的 `params` 和 `query` 有什么区别？为什么用 `path` 跳转时，传进去的 `params` 可能丢了？
4. **Docker**：`docker exec` 和 `docker attach` 有什么区别？退出终端时，容器会不会一起停掉？

下面的业务案例都是**教学示例**，不是已核实的事故，也不要直接当作个人项目经历。

---

## 第 1 题：`Comparable` 和 `Comparator` 有什么区别？比较结果为什么不能随便用两个整数相减？

### 一、标准答（先是什么、为什么）

**先把几个词讲清楚**

- **排序**：把一组数据按某种规则重新排列，例如订单按金额从小到大，或者按创建时间从新到旧。
- **比较**：排序之前，程序必须能判断两个元素谁在前、谁在后、或者两者相等。这个判断规则就是比较规则。
- **`Comparable`**：Java 提供的一个接口。接口可以理解成一份约定：谁实现了它，谁就必须提供约定里的方法。`Comparable` 约定的方法是 `compareTo`。它写在元素自己的类里面，表示这个类有一种默认的比较规则，也叫自然顺序。
- **`Comparator`**：也是一个接口，约定的方法是 `compare`。它通常写在元素类的外面，表示另外准备一套比较规则。同一个类可以同时准备多套 `Comparator`，例如一套按金额，一套按时间。
- **自然顺序**：类自己规定的默认顺序。例如 `Integer` 的自然顺序是数字从小到大，`String` 的自然顺序是按字符编码逐个比较。

**标准答**

`Comparable` 和 `Comparator` 都用来告诉程序「两个对象谁排在前面」，但规则放的位置不同，能准备的规则数量也不同。

1. `Comparable` 由元素类自己实现，方法是 `compareTo(另一个对象)`。调用方式类似 `a.compareTo(b)`。一个类通常只定义一种自然顺序。
2. `Comparator` 是单独的比较器，方法是 `compare(第一个对象, 第二个对象)`。调用方式类似 `comparator.compare(a, b)`。它可以定义在类外面，也可以为一个类准备多套排序规则。
3. 两者的返回值含义相同：负数表示第一个对象应排在第二个对象前面，0 表示两者在这个比较规则下相等，正数表示第一个对象应排在第二个对象后面。
4. `Collections.sort(list)`、`list.sort(null)` 这类写法，要求元素实现 `Comparable`。`list.sort(某个比较器)` 则使用传入的 `Comparator`，不要求元素自己实现 `Comparable`。
5. `TreeSet`、`TreeMap` 会按比较规则维持顺序。如果没有传入 `Comparator`，就使用元素的自然顺序。

为什么需要两套机制：有些对象确实有一个公认的默认顺序，例如金额、日期。但业务里经常还要临时换规则，例如同一批订单有时按金额排，有时按下单时间排。如果把所有规则都写进类里面，类会越来越乱，而且一种自然顺序放不下多种业务排序。所以默认规则放在 `Comparable`，额外规则放在 `Comparator`。

### 二、延伸（步骤、原理、对比和边界）

**1. 先看 `Comparable`：规则写在类里面**

下面的输入是三个订单。`Order` 自己实现 `Comparable`，默认按金额从小到大。

```java
import java.util.*;

class Order implements Comparable<Order> {
    private final String id;
    private final int amount;
    private final long createdAt;

    Order(String id, int amount, long createdAt) {
        this.id = id;
        this.amount = amount;
        this.createdAt = createdAt;
    }

    String getId() { return id; }
    int getAmount() { return amount; }
    long getCreatedAt() { return createdAt; }

    @Override
    public int compareTo(Order other) {
        return Integer.compare(this.amount, other.amount);
    }
}

public class Demo {
    public static void main(String[] args) {
        List<Order> orders = new ArrayList<>();
        orders.add(new Order("A003", 120, 30));
        orders.add(new Order("A001", 80, 10));
        orders.add(new Order("A002", 200, 20));

        Collections.sort(orders);
        for (Order order : orders) {
            System.out.println(order.getId() + ":" + order.getAmount());
        }
    }
}
```

执行顺序是：

1. 三个订单按加入顺序放进列表：`A003` 金额 120，`A001` 金额 80，`A002` 金额 200。
2. `Collections.sort(orders)` 发现 `Order` 实现了 `Comparable`，于是调用订单自己的 `compareTo`。
3. `Integer.compare(this.amount, other.amount)` 比较两个金额。当前金额更小，返回负数；相等返回 0；当前金额更大，返回正数。
4. 排序结束后，输出是：

```text
A001:80
A003:120
A002:200
```

关键行是 `return Integer.compare(this.amount, other.amount);`。它决定默认顺序是金额升序。这里没有用 `this.amount - other.amount`，原因见后面的溢出说明。

**2. 再看 `Comparator`：规则写在类外面**

如果同一批订单还要按创建时间从新到旧排列，不必改 `Order` 的 `compareTo`，可以另写一个比较器：

```java
orders.sort(Comparator.comparingLong(Order::getCreatedAt).reversed());
for (Order order : orders) {
    System.out.println(order.getId() + ":" + order.getCreatedAt());
}
```

执行顺序是：

1. `Comparator.comparingLong(Order::getCreatedAt)` 生成一个按 `createdAt` 从小到大比较的比较器。
2. `.reversed()` 把这个规则反过来，变成从大到小。
3. `orders.sort(...)` 使用这个比较器，而不是 `Order.compareTo`。
4. 假设三个订单的创建时间分别是 `A001` 为 10，`A002` 为 20，`A003` 为 30，输出是：

```text
A003:30
A002:20
A001:10
```

如果还要「先按金额升序，金额相同再按时间升序」，可以继续串联：

```java
orders.sort(
    Comparator.comparingInt(Order::getAmount)
        .thenComparingLong(Order::getCreatedAt)
);
```

`thenComparingLong` 的意思是：前一个规则分不出先后时，再用后一个规则。

**3. 返回值只看正负，不看具体数值是多少**

比较方法的约定是：

- 返回负数：第一个对象排在前面。
- 返回 0：在这个规则下视为相等。
- 返回正数：第一个对象排在后面。

返回 `-1` 和返回 `-100` 对排序来说是同一类结果。不要依赖具体数值去做别的业务判断。

**4. 为什么不要用减法直接当比较结果**

有人会写：

```java
return this.amount - other.amount;
```

如果两个 `int` 的差超出了 `int` 能表示的范围，结果会溢出，正负号可能反过来。

`int` 的范围大约是负 21 亿到正 21 亿。看这个输入：

```java
int left = Integer.MIN_VALUE; // -2147483648
int right = 1;
System.out.println(left - right);
System.out.println(Integer.compare(left, right));
```

执行顺序是：

1. `left` 是 `int` 的最小值。
2. `left - right` 本应得到一个更小的负数，但这个数超出了 `int` 范围，溢出后变成正数 `2147483647`。
3. `Integer.compare(left, right)` 不会用可能溢出的减法，它直接比较大小，返回负数。

输出是：

```text
2147483647
-1
```

如果排序使用了溢出后的正数，程序会误以为最小值反而更大，顺序就错了。金额、时间戳、编号如果可能相差很大，都应该用 `Integer.compare`、`Long.compare`，或者 `Comparator.comparingInt` 这类方法。

**5. 比较规则必须前后一致**

排序算法要求比较规则满足几个基本条件：

1. 如果 `a` 排在 `b` 前面，那么 `b` 就应排在 `a` 后面。不能两次比较互相矛盾。
2. 如果 `a` 在 `b` 前面，`b` 在 `c` 前面，那么 `a` 也应在 `c` 前面。这叫传递性。
3. 同一个对象和自己比较，结果应为 0。

如果规则违反这些条件，Java 的排序在某些情况下会抛出 `IllegalArgumentException`，提示比较方法违反了约定。常见原因包括：比较时用了会变化的字段；两个方向的判断写反；用减法导致溢出后正负号错误。

**6. 比较结果为 0，不等于 `equals` 一定为 true**

`TreeSet` 和 `TreeMap` 判断「是不是同一个元素」，依据的是比较结果是否为 0，而不是 `equals`。

例如一个按金额排序的 `TreeSet<Order>`。如果两个不同订单金额相同，`compareTo` 返回 0，`TreeSet` 会认为它们重复，后加入的那个不会被保存。即使这两个订单的订单号不同，`equals` 也可能认为它们不是同一个对象。

所以如果集合要按业务字段排序，又不能丢掉「字段相同但本身不同」的元素，比较规则里要继续比较一个能区分元素的字段，例如订单号。也可以改用普通列表排序，而不是用 `TreeSet` 去重。

**7. 和 `equals`、`hashCode` 的边界**

`equals` 回答的是两个对象是否相等。`hashCode` 用于哈希表快速定位。`compareTo` 和 `compare` 回答的是排序先后。三者相关，但不是同一个问题。11 月 4 日讲过 `equals` 与 `hashCode`，今天只需要记住：用于 `TreeSet`、`TreeMap` 时，比较结果为 0 的含义要和业务上的「重复」一致。

空值也要单独处理。如果字段可能是 `null`，直接调用字段的 `compareTo` 可能空指针。可以使用 `Comparator.nullsFirst` 或 `Comparator.nullsLast`，明确空值排在最前还是最后。

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**

一个订单列表接口需要支持两种排序：默认按金额从低到高，运营筛选时按创建时间从新到旧。开发时把默认规则写进了 `Order.compareTo`，金额比较使用了 `this.amount - other.amount`。测试数据金额都比较小，顺序正确。后来导入了一批金额差值很大的历史订单，列表顺序出现错乱。另一个页面用 `TreeSet` 按金额去重，结果金额相同、订单号不同的订单只剩下一条。

**按发生顺序看**

1. 默认排序调用 `Order.compareTo`。小金额数据相减没有溢出，所以测试没有暴露问题。
2. 历史订单里出现了接近 `int` 边界的差值。减法溢出后，本应返回负数的比较变成了正数。
3. 排序算法按照错误的正负号调整位置，页面上金额更小的订单反而排到了后面。
4. 排查时先核对比较方法的返回值，而不是先怀疑前端渲染。把出问题的两个金额拿出来，分别打印相减结果和 `Integer.compare` 的结果，就能看到正负号不一致。
5. 修复方式是把减法改成 `Integer.compare`。如果金额用的是 `long`，就用 `Long.compare`。
6. 按时间倒序的需求不要再改 `compareTo`，而是单独提供 `Comparator`，避免默认规则和页面规则互相覆盖。
7. `TreeSet` 丢数据的原因不同：它把比较结果为 0 当成重复。金额相同但订单号不同的订单被当成了同一个元素。处理时在比较器后面追加订单号比较，或者不用 `TreeSet` 承担这种去重。
8. 修复后用三组数据回归：普通金额、接近整数边界的金额、金额相同但订单号不同的订单。分别确认顺序和保留下来的条数。

这个例子里有两个不同问题：一个是比较结果溢出，一个是「比较相等」被集合当成「元素重复」。它们都和比较规则有关，但不能用同一个修改一起糊弄过去。

### 四、两年经验怎么答更像实战

可以这样答：

1. 先说用途：两者都用于决定排序先后，返回负数、0、正数。
2. 再说位置：`Comparable` 是类自己的自然顺序，方法是 `compareTo`；`Comparator` 是外部比较器，方法是 `compare`，适合多种排序规则。
3. 补一句调用：不传比较器时使用自然顺序；传入比较器时使用比较器。`TreeSet`、`TreeMap` 也是这样选择规则。
4. 讲边界：不要用两个整数相减作为返回值，差值溢出后正负号可能反转，应使用 `Integer.compare` 或 `Long.compare`。
5. 再讲 `TreeSet`：它用比较结果是否为 0 判断重复，不一定看 `equals`。字段相同但对象不同时，要把能区分对象的字段加入比较规则。
6. 最后说空值和一致性：可能为空的字段要规定空值位置；比较规则前后矛盾时，排序可能抛出违反比较约定的异常。

---

## 第 2 题：`EXISTS` 和 `IN` 有什么区别？`NOT IN` 遇到 NULL 时为什么可能查不到数据？

### 一、标准答（先是什么、为什么）

**先把几个词讲清楚**

- **子查询**：写在一条 SQL 里面的另一条查询。外面那条叫外层查询，里面那条叫子查询。
- **`IN`**：判断某个值是否出现在一组值里。这组值可以手写，例如 `status IN ('PAID', 'DONE')`，也可以来自子查询。
- **`EXISTS`**：判断子查询是否至少返回一行。它关心的是「有没有」，不关心子查询具体查出了哪些列。
- **相关子查询**：子查询里用到了外层查询当前这一行的字段。外层每拿出一行，子查询都要结合这一行再判断一次。
- **`NULL`**：数据库里的「未知」或「没有值」，不是空字符串，也不是数字 0。`NULL` 和任何值比较，结果都不是普通的真或假，而是未知。12 月 26 日讲过 `NULL` 不能用 `= NULL` 判断，今天会用到同一个性质。
- **半连接**：数据库内部的一种连接方式。它只关心右表是否存在匹配行，找到一条匹配就可以认为条件成立，不必把右表的匹配行全部拼出来。优化器有时会把 `IN` 或 `EXISTS` 改写成半连接。优化器是 MySQL 决定「这条 SQL 具体怎么执行」的部分。

**标准答**

`EXISTS` 和 `IN` 都可以用来表达「满足某个关联条件的数据是否存在」，但判断方式不同。

1. `IN` 判断外层的某个值，是否落在后面那组值或子查询结果中。
2. `EXISTS` 判断子查询有没有返回至少一行。子查询返回一行，`EXISTS` 就为真；一行都没有，就为假。
3. `EXISTS` 后面的子查询经常是相关子查询，例如用外层订单的用户编号，去用户表里找是否存在对应且状态正常的用户。
4. 在结果含义上，很多「是否存在」的查询，`IN` 和 `EXISTS` 可以写出等价结果。不能简单说某一个永远更快。MySQL 可能把它们改写成相近的执行方式，最终要看执行计划。执行计划是数据库给出的实际查找路径。
5. `NOT IN` 和 `NOT EXISTS` 的差别更需要小心。如果 `NOT IN` 的子查询结果里包含 `NULL`，整个条件可能变成未知，外层一行都查不出来。`NOT EXISTS` 判断的是「有没有匹配行」，子查询某列是 `NULL` 时，通常不会因为这个原因把结果全部变成未知。

为什么需要这两个写法：业务经常要问「这个订单的用户是否还存在」「这个用户有没有下过单」。这类问题不一定要把对方表的所有字段查出来，只需要判断关联数据在不在。`IN` 和 `EXISTS` 都是这种判断的写法。选择时既要看语义是否正确，也要看 NULL 和执行计划。

### 二、延伸（步骤、原理、对比和边界）

**1. 用同一组数据看 `IN` 和 `EXISTS`**

准备两张表。用户表：

| id | name | status |
| --- | --- | --- |
| 1 | 小林 | NORMAL |
| 2 | 小周 | DISABLED |
| 3 | 小陈 | NORMAL |

订单表：

| id | user_id | amount |
| --- | --- | --- |
| 101 | 1 | 80 |
| 102 | 2 | 120 |
| 103 | 3 | 60 |
| 104 | 9 | 30 |

订单 104 的 `user_id` 是 9，用户表里没有这个用户。

用 `IN` 查询「用户状态为 NORMAL 的订单」：

```sql
SELECT id, user_id
FROM orders
WHERE user_id IN (
    SELECT id
    FROM users
    WHERE status = 'NORMAL'
);
```

执行顺序可以这样理解：

1. 子查询先找出状态为 `NORMAL` 的用户编号，得到 1 和 3。
2. 外层逐个看订单的 `user_id` 是否在这组编号里。
3. 订单 101 的用户是 1，保留。
4. 订单 102 的用户是 2，状态是 `DISABLED`，不保留。
5. 订单 103 的用户是 3，保留。
6. 订单 104 的用户是 9，不在结果里，不保留。
7. 查询结果是订单 101 和 103。

用 `EXISTS` 表达同一个问题：

```sql
SELECT o.id, o.user_id
FROM orders o
WHERE EXISTS (
    SELECT 1
    FROM users u
    WHERE u.id = o.user_id
      AND u.status = 'NORMAL'
);
```

执行顺序可以这样理解：

1. 外层先拿到订单 101。子查询去用户表找 `id = 1` 且状态为 `NORMAL` 的行，找到了，`EXISTS` 为真，保留。
2. 订单 102 对应的用户存在，但状态不是 `NORMAL`，子查询没有返回行，不保留。
3. 订单 103 对应正常用户，保留。
4. 订单 104 找不到用户 9，不保留。
5. 结果同样是订单 101 和 103。

`SELECT 1` 只是常见写法。`EXISTS` 只判断有没有行，不使用这一列的具体值。写成 `SELECT *` 通常也不会改变 `EXISTS` 的判断含义，但没有必要为了这个判断把所有列都取出来。

**2. `NOT IN` 遇到 NULL 为什么会出问题**

`NOT IN` 的意思是：这个值不等于列表里的每一个值。

如果列表里有 `NULL`，其中一次比较会变成「这个值不等于未知」。这个比较的结果是未知，不是真。只要有一次比较是未知，并且没有出现明确的相等，整个 `NOT IN` 就不会变成真。

看一个教学用的查询：

```sql
SELECT 101
WHERE 101 NOT IN (1, 2, NULL);
```

执行顺序是：

1. 101 不等于 1，这一步为真。
2. 101 不等于 2，这一步为真。
3. 101 和 `NULL` 比较「不等于」，结果是未知。
4. 前面都没有发现 101 等于列表中的某个值，但最后存在未知，所以整个 `NOT IN` 不是真。
5. `WHERE` 只保留条件为真的行，因此这一行不会被返回。

如果业务表的子查询结果里混进了 `NULL`，`NOT IN` 可能让外层结果变成空，即使有些外层值其实并不在那组已知值里。

`NOT EXISTS` 的判断不同：

```sql
SELECT o.id
FROM orders o
WHERE NOT EXISTS (
    SELECT 1
    FROM users u
    WHERE u.id = o.user_id
);
```

它问的是：用户表里有没有 `id` 等于当前订单 `user_id` 的行。有匹配行，`EXISTS` 为真，`NOT EXISTS` 为假。没有匹配行，`NOT EXISTS` 为真。用户表某一列即使有 `NULL`，也不会像 `NOT IN` 那样，因为「和 NULL 比较」把整批结果变成未知。

不过，如果关联字段本身是 `NULL`，`u.id = o.user_id` 也不会成立。这表示「NULL 不等于任何具体编号」，不是 `NOT IN` 那种列表污染。两种情况要分开说。

**3. 不要背「小表用 IN，大表用 EXISTS」**

旧资料里常见这种经验说法，但它不是稳定规则。原因是：

1. MySQL 优化器可能改写子查询。`IN` 子查询可能被转换成半连接，`EXISTS` 也可能被转换成类似的存在性判断。
2. 是否使用索引、表的数据量、条件过滤掉多少行，都会改变成本。
3. 相关子查询如果对外层每一行都执行一次，而且内层没有合适索引，确实可能很慢。但这取决于执行计划，不取决于关键字本身叫 `IN` 还是 `EXISTS`。

面试里更稳的说法是：先保证语义正确，尤其是 `NOT IN` 的 NULL 问题；性能用 `EXPLAIN` 看实际计划，再决定是否改写、加索引或调整条件。`EXPLAIN` 用来查看执行计划。12 月 12 日讲过它的基本用法。

**4. `IN` 的列表和子查询**

`IN` 后面可以直接写固定列表：

```sql
SELECT id FROM orders WHERE user_id IN (1, 3);
```

也可以写子查询。固定列表很短时，语义直观。列表特别长时，SQL 文本会变大，也不利于维护，通常应改成关联查询或临时表方案，而不是把成千上万个编号拼进 SQL。

**5. 和 JOIN 的边界**

如果不仅要判断「存在」，还要把对方表的字段查出来，通常使用 `JOIN`。`EXISTS` 和 `IN` 更适合只做筛选。

如果对方表对同一个外层行有多条匹配，普通 `JOIN` 可能把外层行重复展开。`EXISTS` 只判断存在，不会因为匹配了多行就把外层行变成多行。这是「存在性判断」和「把两表拼在一起」的区别。

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**

运营要导出「还没有成功支付记录的用户」，用于提醒。开发写了：

```sql
SELECT u.id, u.name
FROM users u
WHERE u.id NOT IN (
    SELECT p.user_id
    FROM payments p
    WHERE p.status = 'SUCCESS'
);
```

测试库里，支付表的 `user_id` 都有值，结果正确。上线后的支付表里，有少量历史记录的 `user_id` 是 `NULL`，导出结果突然变成空列表。页面没有报错，只是没有数据。

**按发生顺序看**

1. 子查询查出所有成功支付的 `user_id`。其中既有正常用户编号，也有 `NULL`。
2. 外层对每个用户判断 `u.id NOT IN (这些编号)`。
3. 对一个其实没有成功支付的用户，它和各个正常编号都不相等，但和 `NULL` 做比较时结果是未知。
4. `NOT IN` 因此不能得到真。`WHERE` 不保留这一行。
5. 其他用户也遇到同样的未知结果，于是整个导出为空。
6. 这个问题容易被误判成「确实没有未支付用户」，因为 SQL 执行成功，没有异常栈。
7. 排查时先单独执行子查询，检查结果里有没有 `NULL`。如果有，再对比改写后的结果。
8. 一种改法是排除子查询中的空值：

```sql
SELECT u.id, u.name
FROM users u
WHERE u.id NOT IN (
    SELECT p.user_id
    FROM payments p
    WHERE p.status = 'SUCCESS'
      AND p.user_id IS NOT NULL
);
```

9. 另一种更直接表达「不存在成功支付」的写法是：

```sql
SELECT u.id, u.name
FROM users u
WHERE NOT EXISTS (
    SELECT 1
    FROM payments p
    WHERE p.user_id = u.id
      AND p.status = 'SUCCESS'
);
```

10. 改完后要同时核对两类用户：确实没有成功支付的用户应该出现；已经成功支付的用户不应该出现。还要确认历史空用户编号不会再次把结果清空。
11. 如果数据本身不允许支付记录缺少用户编号，还应回头检查写入约束，避免脏数据继续进入支付表。这是数据质量问题，和查询改写要分开处理。

### 四、两年经验怎么答更像实战

可以这样答：

1. 先区分判断对象：`IN` 判断某个值在不在一组值里；`EXISTS` 判断子查询有没有返回行。
2. 说明很多存在性查询两者都能写，结果可以等价，但不能据此说谁永远更快。
3. 说明性能要看优化器是否改写成半连接、有没有索引、过滤条件能去掉多少数据，用 `EXPLAIN` 验证。
4. 重点讲 `NOT IN`：子查询结果含 `NULL` 时，比较会出现未知，外层可能一行都查不到。
5. 对比 `NOT EXISTS`：它按是否存在匹配行判断，通常更适合表达「不存在」，也能避开 `NOT IN` 被 `NULL` 污染的问题。
6. 补边界：如果还要取对方表字段，用 `JOIN`；如果对方一对多，普通 `JOIN` 可能重复外层行，而 `EXISTS` 不会因为多条匹配而重复。

---

## 第 3 题：Vue Router 里的 `params` 和 `query` 有什么区别？为什么用 `path` 跳转时，传进去的 `params` 可能丢了？

### 一、标准答（先是什么、为什么）

**先把几个词讲清楚**

- **Vue Router**：Vue 的官方路由库。路由用来决定「当前网址对应显示哪个页面组件」。组件是页面上可复用的一块界面。
- **路径**：网址中表示页面位置的部分，例如 `/orders/102`。
- **`params`**：路径参数。它是路径本身的一段，需要在路由配置里先声明占位，例如 `/orders/:id`。这里的 `:id` 表示这一段由实际值填入。访问 `/orders/102` 时，`id` 就是 `102`。
- **`query`**：查询参数。它写在问号后面，例如 `/orders?status=PAID&page=2`。它不属于路径占位，而是附加在地址上的筛选条件。
- **命名路由**：给路由配置起一个名字，例如 `name: 'orderDetail'`。跳转时可以用名字找到这条路由，再把 `params` 填进去。
- **刷新**：浏览器重新加载当前地址。地址栏里还在的内容，刷新后通常还能读到；只存在内存里、没有写进地址的内容，刷新后会丢失。

**标准答**

`params` 和 `query` 都能把数据带到下一个页面，但它们在地址中的位置和声明方式不同。

1. `params` 是路径的一部分，例如 `/orders/102`。路由配置要写成 `/orders/:id`，页面里用 `route.params.id` 读取。
2. `query` 是问号后面的键值对，例如 `/orders?status=PAID`。路由配置不必为每个查询参数单独声明占位，页面里用 `route.query.status` 读取。
3. `params` 更适合标识「这是哪一个资源」，例如订单详情的订单号。`query` 更适合标识「这个列表怎么筛选、第几页」，例如状态和页码。
4. 在 Vue Router 4 中，如果跳转时写的是 `path`，同时在对象里放 `params`，这些 `params` 会被忽略。要用命名路由的 `name` 配合 `params`，或者直接把参数拼进 `path` 字符串。`query` 不受这个限制，配合 `path` 或 `name` 都可以。
5. Vue Router 4 不会保留路由配置里没有声明的 `params`。如果路径里没有 `:id`，即使跳转时传了 `id`，到达后也可能读不到。
6. 只要参数已经体现在地址栏里，刷新页面后通常还能读到。`params` 在路径中，`query` 在问号后，两者都可以随地址保留。不要把它们和「只放在组件内存里的状态」混为一谈。

为什么需要区分：详情页和列表页传递的数据性质不同。订单号决定打开哪一张详情，适合放在路径里，地址也更像一个稳定的资源位置。列表的筛选条件和页码经常变化，适合放在查询参数里，路径本身仍然表示「订单列表」这个页面。

### 二、延伸（步骤、原理、对比和边界）

**1. 路由配置决定 `params` 从哪里来**

```js
const routes = [
  { path: '/orders', name: 'orderList', component: OrderList },
  { path: '/orders/:id', name: 'orderDetail', component: OrderDetail }
]
```

- `/orders` 是列表页，没有路径参数。
- `/orders/:id` 是详情页，`:id` 是路径参数占位。

访问 `/orders/102?from=list` 时：

1. 路径是 `/orders/102`，匹配详情路由。
2. `route.params.id` 是字符串 `'102'`。
3. 问号后面的 `from=list` 进入 `route.query`，`route.query.from` 是 `'list'`。

路径参数读出来通常是字符串。即使看起来像数字，也不要直接当成数字类型使用。需要计算时，先转换，并处理转换失败的情况。

**2. 正确跳转到详情页**

使用命名路由：

```js
router.push({
  name: 'orderDetail',
  params: { id: '102' },
  query: { from: 'list' }
})
```

执行顺序是：

1. Vue Router 根据 `name: 'orderDetail'` 找到路径 `/orders/:id`。
2. 用 `params.id` 的 `'102'` 替换 `:id`，得到 `/orders/102`。
3. 再把 `query` 拼到问号后面，地址变成 `/orders/102?from=list`。
4. 详情页读取 `route.params.id` 和 `route.query.from`，分别得到 `'102'` 和 `'list'`。

也可以直接写完整路径：

```js
router.push({
  path: '/orders/102',
  query: { from: 'list' }
})
```

这样地址同样是 `/orders/102?from=list`。

**3. 用 `path` 同时传 `params`，参数为什么会丢**

错误写法：

```js
router.push({
  path: '/orders/:id',
  params: { id: '102' }
})
```

或者：

```js
router.push({
  path: '/orders/detail',
  params: { id: '102' }
})
```

在 Vue Router 4 中，只要使用了 `path`，旁边的 `params` 对象就会被忽略。第一种写法甚至可能把字面量 `:id` 留在地址里，而不是替换成 `102`。第二种写法的地址仍是 `/orders/detail`，详情页读 `route.params.id` 时拿不到 `102`。

正确处理是二选一：

1. 改用 `name`，让路由根据配置把 `params` 填进路径。
2. 继续用 `path`，但自己把值写进路径，例如 `path: '/orders/102'`。

**4. 没有在路径中声明的参数，Vue Router 4 不会替你保存**

Vue Router 3 允许传递一些没有出现在路径里的 `params`，它们可以暂时跟着这次导航存在，但刷新后会丢失。Vue Router 4 去掉了这种行为。没有写进路径的参数，不会因为你放进了 `params` 对象就被保留。

所以如果一个值必须在刷新后还在，就要让它出现在地址里：要么成为已声明的路径参数，要么成为查询参数。如果它只是页面内部的临时状态，也可以放在组件状态或 Pinia 里，但要接受刷新后需要重新获取。Pinia 是 Vue 的状态管理库，11 月 20 日讲过。

**5. 同一个详情组件，参数变了，组件不一定重新创建**

从 `/orders/101` 跳到 `/orders/102` 时，匹配的还是同一个详情组件。Vue Router 为了复用，可能不会销毁并重新创建这个组件。如果页面只在创建时读取一次 `route.params.id`，界面可能还显示 101 的数据。

处理方式是监听参数变化，参数变化后再重新请求详情：

```js
import { watch } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

watch(
  () => route.params.id,
  (id) => {
    loadOrder(id)
  },
  { immediate: true }
)
```

执行顺序是：

1. `useRoute()` 取得当前路由对象。
2. `watch` 观察 `route.params.id`。`watch` 用来在某个值变化后执行一段逻辑。12 月 19 日讲过 `watch`。
3. `immediate: true` 表示刚开始监听时也先执行一次，所以首次进入页面会加载当前订单。
4. 之后从订单 101 切到 102，`id` 变化，再次调用 `loadOrder`。

**6. `query` 的常见边界**

1. 查询参数的值读出来通常是字符串。`page=2` 读到的是 `'2'`，不是数字 2。
2. 同一个键出现多次时，值可能变成数组。页面如果默认它一定是字符串，要处理这种可能。
3. 查询参数会出现在地址栏，也可能进入访问日志。不要把密码、令牌这类敏感信息放进 `query`。
4. 修改筛选条件时，如果希望浏览器后退能回到上一次筛选，应通过路由更新 `query`，而不是只改组件内部变量。

**7. 和 hash 模式、history 模式的关系**

12 月 10 日讲过 hash 模式和 history 模式。那道题关注的是地址里的 `#` 以及刷新时服务器如何返回页面。今天关注的是参数放在路径里，还是放在问号后面。两种模式都可以使用 `params` 和 `query`，但查询参数要写在路由能识别的位置。hash 模式常见写法是 `/#/orders?status=PAID`。

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**

订单列表点击「查看详情」后，详情页显示订单号为空，接口请求变成 `/api/orders/undefined`。地址栏是 `/orders/detail`，没有订单号。列表页的跳转代码是：

```js
router.push({
  path: '/orders/detail',
  params: { id: row.id }
})
```

开发者在列表页打印了 `row.id`，确认点击时编号存在，于是怀疑详情页读取方式错了。

**按发生顺序看**

1. 用户点击某一行，列表页拿到这一行的订单号，例如 `102`。
2. 跳转使用了 `path`，同时把订单号放在 `params` 里。
3. Vue Router 4 使用 `path` 时忽略 `params`，所以地址没有变成包含 `102` 的路径。
4. 详情页执行 `route.params.id`，得到 `undefined`。
5. 页面继续用这个空值请求接口，后端收到的是无效订单号。
6. 排查时先看地址栏，而不是先改接口。地址里没有订单号，说明参数在导航时就没有写进地址。
7. 如果路由配置是 `/orders/:id`，修复可以改成：

```js
router.push({
  name: 'orderDetail',
  params: { id: String(row.id) }
})
```

8. 也可以保持路径跳转，但把编号写进路径：

```js
router.push({
  path: '/orders/' + row.id
})
```

9. 修复后地址应类似 `/orders/102`。刷新这个地址，详情页仍应能读到 `102`。
10. 再从订单 102 跳到订单 103，确认详情组件如果被复用，也会因为监听了参数变化而重新加载，而不是继续显示上一张订单。

这个例子的关键不是「`params` 不能用」，而是「用 `path` 跳转时，`params` 对象不会被采用」。

### 四、两年经验怎么答更像实战

可以这样答：

1. 先说位置：`params` 在路径中，需要路由配置声明，例如 `/orders/:id`；`query` 在问号后面，例如 `?page=2`。
2. 再说用途：资源编号适合 `params`，筛选、分页、来源标记适合 `query`。
3. 指出读取方式：`route.params.id` 和 `route.query.page`。它们通常是字符串。
4. 讲 Vue Router 4 的坑：使用 `path` 跳转时，`params` 会被忽略。应使用命名路由加 `params`，或者把参数直接写进 `path`。
5. 讲声明边界：没有出现在路径配置中的 `params`，在 Vue Router 4 中不会被保留。需要刷新后仍在的值，要写进地址。
6. 讲组件复用：同一路由只改变参数时，组件可能不重新创建，需要监听参数变化后重新请求。
7. 补安全边界：查询参数会出现在地址栏，不要放敏感信息。

---

## 第 4 题：`docker exec` 和 `docker attach` 有什么区别？退出终端时，容器会不会一起停掉？

### 一、标准答（先是什么、为什么）

**先把几个词讲清楚**

- **镜像**：打包好的只读模板，里面有程序运行需要的文件和启动说明。11 月 25 日讲过镜像和容器的区别。
- **容器**：镜像运行起来后的实例。一个镜像可以启动多个容器。
- **容器的主进程**：容器启动时按配置运行的那个主要程序，通常是容器里的 1 号进程。例如一个 Java 服务容器，主进程往往就是这个 Java 程序。主进程退出，容器通常也就停止。
- **终端**：你输入命令、查看输出的那个交互窗口。
- **标准输入、标准输出、标准错误**：程序接收输入、输出正常信息、输出错误信息的三个通道。12 月 27 日讲过它们和重定向的关系。
- **`docker exec`**：在一个已经运行的容器里，另外启动一个新进程。常用写法是 `docker exec -it 容器名 bash`，意思是新开一个交互式 shell。shell 是接收并执行命令的程序。
- **`docker attach`**：把当前终端接到容器主进程的输入和输出上。它不会为了这次连接再启动一个新的主程序。
- **`-i` 和 `-t`**：`-i` 表示保持标准输入打开，这样你输入的内容能传给容器里的进程。`-t` 表示分配一个伪终端，让交互式命令的提示符、窗口行为更像普通终端。

**标准答**

`docker exec` 和 `docker attach` 都能让你和容器里的程序交互，但连接的对象不同。

1. `docker exec` 在运行中的容器里启动一个新进程。你进入的 shell 是额外进程，不是容器原来的主进程。
2. `docker attach` 连接的是容器主进程的标准输入、标准输出和标准错误。你看到的是主进程正在输出的内容，你输入的内容也会交给主进程。
3. 在 `docker exec` 打开的 shell 里执行 `exit`，通常只是结束这个额外的 shell。容器主进程还在，容器继续运行。
4. 在 `docker attach` 中，如果按 `Ctrl+C`，这个信号可能交给主进程。如果主进程因此退出，容器也会停止。
5. `attach` 可以用脱离快捷键离开，而不停止主进程。默认脱离快捷键是先按 `Ctrl+P`，再按 `Ctrl+Q`。脱离只是当前终端不再连接，容器继续运行。
6. 两者都要求容器正在运行。已经停止的容器没有正在运行的主进程，也不能在里面再执行新进程。

为什么需要区分：排查容器时，经常只是想进去看文件、看进程、执行一条检查命令。这时应该用 `exec`，避免误碰主进程。只有确实要观察或输入主进程本身的终端时，才使用 `attach`。如果只是看日志，通常优先用 `docker logs`，不必 attach 上去。

### 二、延伸（步骤、原理、对比和边界）

**1. `docker exec` 按什么顺序发生**

假设容器 `order-service` 正在运行，主进程是 Java 程序。

```bash
docker exec -it order-service bash
```

执行顺序是：

1. Docker 先确认 `order-service` 存在并且正在运行。
2. 它在这个容器的环境里启动一个新的 `bash` 进程。
3. `-i` 让你的键盘输入可以传给这个 `bash`，`-t` 给它分配交互终端。
4. 你在这个 shell 里执行 `ls`、`ps` 或查看配置文件，这些命令也是容器内的额外进程。
5. 输入 `exit` 后，这个 `bash` 结束。Java 主进程没有被这次退出带走，容器仍然运行。

如果只想执行一条命令然后回到原来的终端，可以不进入交互 shell：

```bash
docker exec order-service ls /app
```

它启动 `ls`，打印 `/app` 目录内容，命令结束后回到宿主机终端。宿主机是运行 Docker 的那台机器。

**2. `docker attach` 按什么顺序发生**

```bash
docker attach order-service
```

执行顺序是：

1. Docker 确认容器正在运行。
2. 当前终端连接到容器主进程的输入和输出。
3. 如果主进程是 Java 服务，你通常会看到这个服务的输出，而不是一个 shell 提示符。
4. 你输入的内容会交给 Java 进程。如果这个程序并不读取终端输入，输入内容不会变成 shell 命令。
5. 如果按默认脱离键 `Ctrl+P`、`Ctrl+Q`，终端离开这次连接，主进程继续运行。
6. 如果按 `Ctrl+C`，终端通常把中断信号发给主进程。主进程如果按默认方式响应并退出，容器随之停止。

所以「退出 attach」至少有两种含义：脱离连接，或者让主进程收到中断。两者对容器的影响不同。

**3. 为什么 attach 之后看起来像卡住了**

如果主进程没有持续输出，attach 之后屏幕可能没有新内容，也没有命令提示符。这不一定是命令失败，而是你已经接到了主进程，只是主进程此刻没有输出，并且它不是 shell。

这时不要反复输入 Linux 命令，因为这些字符会交给主进程。应使用脱离快捷键离开，再改用 `docker exec` 或 `docker logs`。

**4. 和 `docker logs` 的对比**

- `docker logs` 读取容器已经产生的输出，适合查看历史日志。11 月 28 日讲过容器日志。
- `docker logs -f` 会继续跟随新输出，但不会把你的键盘输入交给主进程。
- `docker attach` 既能看输出，也可能把输入交给主进程，因此误操作的风险更高。

只想看日志时，用 `docker logs`。只想进入容器检查时，用 `docker exec`。

**5. 容器里没有 bash 怎么办**

有些精简镜像没有安装 `bash`。这时 `docker exec -it 容器名 bash` 会失败，提示找不到这个命令。可以尝试：

```bash
docker exec -it order-service sh
```

`sh` 也是一种 shell，很多精简镜像会提供它。如果连 `sh` 也没有，就不能靠进入 shell 排查，需要改看日志、检查镜像内容，或者使用带调试工具的镜像。失败原因是容器里没有这个程序，不是 `exec` 和 `attach` 选错了名字那么简单，但也不应该因此改用 `attach` 去找 shell。`attach` 不会凭空给你一个 shell。

**6. 权限和运行用户**

`docker exec` 默认使用容器配置的用户。11 月 30 日讲过容器非 root 用户。如果容器以普通用户运行，进入后可能没有权限修改某些文件。可以用 `docker exec -u root` 指定用户，但这会提高权限，排查结束后不应把这种做法当成日常运行方式。今天的重点仍是 `exec` 新开进程、`attach` 连接主进程。

**7. 停止容器的边界**

- `exec` 里的 shell 退出，不等于容器停止。
- `attach` 脱离，不等于容器停止。
- `attach` 中让主进程退出，容器会停止。
- `docker stop` 是明确要求容器停止的命令。它会先请求主进程正常结束，超时后再强制结束。11 月 27 日讲过优雅停机。

不要用「我从终端里出来了」判断容器是否还在运行。应再执行 `docker ps`，查看运行中的容器列表。

### 三、业务问题教学示例（教学示例，非已核实事故，请勿当作个人项目经历）

**场景**

订单服务运行在容器 `order-service` 中。值班时需要进入容器查看配置文件。操作的人执行了 `docker attach order-service`，屏幕上出现一些 Java 日志，但没有 shell 提示符。他以为终端卡住，按了 `Ctrl+C`。随后接口开始无法访问，`docker ps` 里看不到这个容器。

**按发生顺序看**

1. 容器原本正常运行，主进程是订单服务的 Java 程序。
2. `docker attach` 把终端接到了这个 Java 主进程，而不是新开一个 shell。
3. 屏幕显示的是主进程输出，所以没有 `bash` 提示符。这是 attach 的正常表现，不是容器失去响应的证据。
4. `Ctrl+C` 把中断信号交给了主进程。Java 进程退出后，容器的主进程不存在了，容器停止。
5. 这时如果改去重启容器，服务可能恢复，但原因仍然是误把 attach 当成了进入 shell。
6. 正确做法是：如果还连在 attach 上，并且主进程尚未退出，先用 `Ctrl+P`、`Ctrl+Q` 脱离。
7. 查看配置应执行 `docker exec -it order-service sh` 或 `bash`，在新 shell 里查看文件。
8. 查看完后在这个 shell 里 `exit`，只结束额外 shell，再用 `docker ps` 确认容器仍在运行。
9. 如果只是看日志，使用 `docker logs --tail 200 order-service`，不必 attach。
10. 如果容器已经因为主进程退出而停止，要先确认停止原因，再按发布流程启动。不要在原因不明时反复 attach 尝试进入。

这个例子说明：进入容器排查和连接主进程不是同一件事。选错命令后，一个看起来普通的退出按键就可能停止服务。

### 四、两年经验怎么答更像实战

可以这样答：

1. 先说区别：`docker exec` 在运行中的容器里启动新进程；`docker attach` 连接容器主进程的输入输出。
2. 再说用途：进容器看文件、执行检查命令，用 `exec`。确实要和主进程的终端交互时，才考虑 `attach`。只看日志用 `docker logs`。
3. 讲退出差异：`exec` 的 shell 执行 `exit`，通常只结束这个额外进程。`attach` 用 `Ctrl+P`、`Ctrl+Q` 是脱离，容器继续运行；`Ctrl+C` 可能让主进程退出，容器随之停止。
4. 讲现象：attach 到 Java 服务后没有 shell 提示符是正常的，因为连接的不是 shell。
5. 讲边界：容器必须正在运行；精简镜像可能没有 `bash`，可以尝试 `sh`，但不能指望 `attach` 提供 shell。
6. 最后说确认方法：离开终端后用 `docker ps` 确认容器是否仍在运行，不要只凭终端是否退出来判断。

---

## 今日配合计划动手练习

今天仍按综合轮换来练，不回到前三天刚讲过的浅拷贝、ArrayList 扩容、Stream、唯一索引和事件修饰符。建议做四件小事：写一个订单类，分别用 `Comparable` 按金额升序、用 `Comparator` 按时间降序排序，再故意用 `Integer.MIN_VALUE - 1` 对比减法溢出和 `Integer.compare` 的结果；在 MySQL 里准备一张用户表和一张支付表，先验证 `IN` 与 `EXISTS` 能查出相同的存在性结果，再往 `NOT IN` 的子查询结果里放入一个 `NULL`，对比 `NOT EXISTS` 的结果；在 Vue Router 4 里分别用 `path` 加 `params`、用 `name` 加 `params` 跳转详情页，观察地址栏和 `route.params`，再在同一详情组件里切换订单号，确认是否需要监听参数；最后启动一个主进程不是 shell 的容器，分别执行 `docker exec` 和 `docker attach`，用脱离快捷键离开 attach，再用 `docker ps` 确认容器仍在运行，不要在业务容器上按 `Ctrl+C` 做这个试验。
