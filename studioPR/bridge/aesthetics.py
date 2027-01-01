"""Creative direction is local. Only explicit preview critiques call the bound agent."""
import re
def direction(brief='',kind='图片',width=0,height=0,*,plan=None):
 import craft
 if kind in craft._AUDIO:return ''
 text=craft.positive(brief)
 route=plan if plan is not None else craft.brief(brief,stage=kind)
 rules=['Taste Skill · 用户指定的媒介、风格、品牌和锁定区域优先。先选一个能表达内容的视觉焦点，用尺度、光色与留白引导视线，装饰必须服务叙事。']
 # Structured callers already send methods. Plain-text clients need the same rules inline.
 if plan is None:rules.extend(route['methods'].values())
 if route['referenceScope']['rhythmOnly']:rules.append('参考仅提取节奏和剪点，禁止迁移参考造型、运镜、配色和声音。')
 elif len(route['referenceScope']['axes'])<7:rules.append('参考片仅应用指定维度 '+', '.join(route['referenceScope']['axes'])+'。')
 if width and height:
  rules.append('竖构图分层，主体避开底部字幕和右侧遮挡。' if width<height else '横向利用视线与动作的前进空间。' if width>height else '方形构图兼顾四边安全区。')
 if 'Ink in Motion' in route['methods'] or re.search('手绘|漫画|插画|二维|矢量|像素风|卡通',text):
  rules.append('沿用笔触、色块和轮廓规律，保留有意的夸张与手工差异，不擅自摄影化。')
 else:
  rules.append('写实画面按真实机位、焦距和统一主光组织透视。区分材质反射、接触影和环境色；人物保留肤质、自然不对称、手部受力与视线，不磨成蜡像。')
 if {'IP as Logo','OpenMontage'} & route['methods'].keys() or re.search('包装|器械',text,re.I):
  rules.append('以产品轮廓和使用细节作证据，标识、比例、材质和包装文字依原图，不编造标签。')
 if {'Motion Canvas','MengTo'} & route['methods'].keys() or re.search('演示|UI',text,re.I):
  rules.append('以真实数据或操作结果为主视觉，按对齐线分组，明确单位和对比基准，不用等宽卡片填空。')
 if kind in ('视频','动画','花字','video'):
  rules.append('动作有准备、发力和停稳。用共同轮廓、方向或遮挡承接下一镜，保持造型与光源连续，关键信息停留可读。')
 rules.append('Impeccable · 出图前在本次构思中排除多余辉光、无意义渐变、重复装饰、裁切和文字拥挤，保证前景对比与层级。无明确要求不加字。以上仅作设计指导，不作画面内容。')
 return ''.join(rules)
