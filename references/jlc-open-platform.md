# 嘉立创开放平台接入

用于查询已授权的嘉立创业务数据。选封装、读取符号/焊盘和画原理图仍走 [EDA CLI](cli-runner.md) 与 [优选器件](preferred-parts.md)。开放平台账号权限不等于EDA库访问或原生工程验收。

## 已实现与未完成

`scripts/jlc_open.py` 使用 Python 3.10+ 标准库实现 JOP 签名和只读 HTTPS POST。无需安装 Java SDK。当前只允许用户接口目录中已观察到的两条PCB查询路径：

| CLI名称 | 路径 | 本轮核对范围 |
| --- | --- | --- |
| `order-price` | `/pcb/order/getWebPriceDetails` | 查询订单明细价格；只确认目录中的名称与路径 |
| `orders-by-serial` | `/pcb/order/getListBySerialCode` | 根据序列码查询订单；只确认目录中的名称与路径 |

以上接口的请求字段和业务成功码仍需读取该应用“查看文档”中的当前定义，不能从方法名称推测。没有预置商品搜索、库存或SMT接口，不把PCB订单接口冒充封装库。新增接口时先核对当前文档、账号授权及副作用，再扩展白名单和测试。

2026-12-09完成签名与本机凭据代码，官方公开签名向量已吻合；没有获得用户的SecretKey，没有完成真实鉴权或业务调用。离线测试不能改写为“已连接”。本轮没有启动EDA或测试板。

## 本机配置

用户在自己的终端运行，三个输入都隐藏，不让Agent读取输入内容：

```powershell
python -X utf8 scripts/jlc_open.py configure
python -X utf8 scripts/jlc_open.py doctor
```

填写同一应用的AppID、AccessKey和对应SecretKey。AccessKey是标识，参与HMAC的是SecretKey。脚本不接收命令行明文密钥，不读取截图中的密钥，也不自动申请或重置权限。

Windows将三项凭据用当前用户的DPAPI加密，保存到 `%LOCALAPPDATA%/pcb-jlc-design/jlc-open.credentials.dpapi`，不进入Skill源码或安装目录。已有配置默认拒绝覆盖，用户要更新时运行 `configure --replace`。DPAPI文件只能在对应Windows用户环境解密，不能当作可分发配置。非Windows可由用户的秘密管理工具注入 `JLC_OPEN_APP_ID`、`JLC_OPEN_ACCESS_KEY`、`JLC_OPEN_SECRET_KEY`；必须三项齐全，环境变量优先且不与本机文件混搭。

`doctor`只检查本机凭据：缺失为`credentials_missing`；已配置为`configured_not_connected`。它不发网络请求，不证明密钥有效、网络可达或账号有某项权限。

## 第一次只读调用

1. 打开已授权接口的“查看文档”，核对字段、业务成功码和是否需要IP白名单。不要以HTTP 200、示例数据或接口目录中的“已获得”代替真实业务回执。
2. 按文档把用户指定查询的参数写入仓库外的UTF-8 JSON文件；不使用真实订单号作为公开示例，也不为验证连接遍历订单。
3. 选择对应CLI名称和文档明确给出的成功码。下例变量需按当前文档赋值，未赋值不能运行：

```powershell
python -X utf8 scripts/jlc_open.py endpoints
python -X utf8 scripts/jlc_open.py request --api orders-by-serial `
  --body $requestJsonPath --success-code $documentedSuccessCode
```

`--success-code`接受JSON整数或字符串，区分数字和字符串，不默认0或200。结果必须同时满足HTTP成功、顶层`code`与指定值同类型且相等，并且没有显式失败标志；未知结构标为`unrecognized_response`。若实际接口使用其他结构，先按回执及文档扩展解析，不能修改成功码来掩盖失败。

请求仅发往官方SDK文档给出的 `https://open-api.jlc.com`。请求体按原始UTF-8字节签名并发送，保留末尾换行；不重复序列化，不关闭TLS证书检查，不跟随重定向，不自动重试。429记录`rate_limited`和`Retry-After`；401、403、业务错误、网络错误分别报告。普通接口只支持POST JSON；文件上传、下单、付款和其他写入不在此入口范围内。

默认回执保存在 `%LOCALAPPDATA%/pcb-jlc-design/jlc-open-logs/` 的独立目录，也可用`--out`指定尚不存在的本地目录。回执保存时间、路径、请求体哈希、HTTP状态、`J-Trace-ID`及脱敏JSON响应，不保存原始鉴权头、签名或密钥；终端不输出业务数据。订单响应仍可能含用户隐私，保留本地，不能随Skill提交。网络中断不自动重发；中断留下的`started`不表示成功。

退出码：0为本次子命令成功（`configure`/`doctor`仍只是本机状态）；1为已尝试请求但未得到业务成功；2为本地配置、输入或取消错误。真实鉴权成功只覆盖实际调用的那个接口，不推断其他权限和EDA能力。

## 开发检查与来源

```powershell
python -X utf8 -m unittest discover -s tests -p test_jlc_open.py -v
```

测试使用官方公开签名示例及模拟HTTP响应，不访问真实订单；Windows同时检查本机DPAPI加解密。不要把公开示例凭据替换为用户密钥。

协议依据（2026-12-09读取）：

- [请求签名](https://open.jlc.com/develop-guide?doc=signature)：五行签名串、末尾换行、HMAC-SHA256/Base64和JOP请求头。
- [基本规则](https://open.jlc.com/develop-guide)：HTTPS、POST、UTF-8、JSON、`J-Trace-ID`以及HTTP成功不代表业务成功。
- [SDK使用](https://open.jlc.com/develop-guide?doc=sdk)：官方服务地址、SDK边界及业务结果检查。

库绑定、引脚到焊盘、电气检查、原生保存读回和实板验收继续分别记录。
