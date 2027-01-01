"""Derive a local editable shot list from a Markdown plan, without changing Core."""
import re


def storyboard(plan):
    body = re.split(r"(?m)^##\s+完整内容\s*$", plan)[-1]
    body = re.split(r"(?m)^##\s+(?:制作约束|参考|附录)", body)[0]
    sections = re.split(r"(?m)^###\s+([^\n]+)", body)
    lines = []
    for title, section in zip(sections[1::2], sections[2::2]):
        parts = re.split(r"(?m)^\s*\*\*([^*\n]+)\*\*\s*$", section)
        visual = [v for label,v in zip(parts[1::2],parts[2::2]) if '画面' in label]
        text = '\n'.join(visual) if visual else parts[0]
        shots = [x.strip(' -\t') for x in re.split(r'[。！？\n]+',text) if x.strip(' -\t')]
        if shots:
            lines.append('# '+title.strip())
            # Keep contiguous actions together within each beat.
            groups=min(len(shots),3)
            for i in range(groups):
                block=shots[i*len(shots)//groups:(i+1)*len(shots)//groups]
                lines.append('，'.join(block).replace('|','｜'))
    if not lines:
        raise ValueError('未识别到分场画面，请在上传脚本中用 Agent 编排分镜或手动分镜。')
    return '\n'.join(lines)

