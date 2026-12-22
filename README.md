# 山河集

地理教学与学习资料共享平台。课程目录按入学年份、培养方向和课程模块组织，当前录入了北京师范大学（珠海校区）2023 级地理科学（优师计划）的教学计划表。其他年级和方向预留独立入口。

成员使用姓名、学号和密码注册，公开互动使用昵称。资料支持免费共享、网盘链接和上传者人工核实的微信扫码付费。开发者可以维护目录、回复私信、退回和删除资料。打赏与购买分开。

## 运行

此仓库是部署用的扁平文件布局。使用 Dockerfile 构建，启动时会将静态资源放入 static 目录。应用根路径为 /，检查端点为 /health。单实例运行，挂载持久卷到 /data，使用 HTTPS。Railway 上需生成公共域名并挂载持久卷后才开放账号服务。自定义域名通过 ATLAS_HOSTS 设置。需要大容量附件存储时，在服务中引用私有桶的 BUCKET、ENDPOINT、REGION、ACCESS_KEY_ID 和 SECRET_ACCESS_KEY。数据库与收款码仍保存在持久卷，需单独备份。

仅在服务的私有终端运行 python app.py bind 绑定开发者。首次绑定也可使用站点所有者保管的随机绑定码。请勿把账号、凭据、用户上传的文件或数据库提交到版本库。独立部署前请在 app.py 中替换 OWNER_HASH，为自己的随机绑定码生成 SHA-256 摘要。

网页每 3 秒检查变更，断线后重连。多设备须使用同一个部署地址。修改程序后，只有在新版本成功部署后才会触发客户端更新。

## 邮箱绑定与找回
部署环境需配置 PUBLIC_BASE_URL（网站 HTTPS 根地址）、MAIL_HOST、MAIL_PORT（默认 587，465 为 SSL）、MAIL_USER、MAIL_PASSWORD 和 MAIL_FROM。请通过部署平台的密钥管理设置，不要写入源码。未配置时邮箱功能不可用。用户须先登录并验证邮箱，才能使用邮箱重置密码；旧账户不会自动绑定。

## 隔离测试
在项目根目录运行：

    for f in tests/test_guest.py tests/test_shanhe_notice.py tests/test_shanhe_recovery.py; do env -i PATH="$PATH" PYTHONPATH=. python3 "$f" || break; done

测试使用临时数据库和模拟邮件，不连接生产数据库、不发送真实邮件。
