"""
   导入 流程的md中图片处理节点：
   替换图片 url
   为图片 生成 摘要

"""
from knowledge.processor.import_process.base import BaseNode, T
from knowledge.processor.import_process.state import ImportGraphState


class MarkDownImageNode(BaseNode):
    """md中图片处理节点"""
    name : str = "md_img_node"
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """md中图片处理处理流程"""
        return state