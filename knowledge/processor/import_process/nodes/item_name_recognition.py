"""
   导入 流程的商品名识别节点：

"""
from knowledge.processor.import_process.base import BaseNode, T
from knowledge.processor.import_process.state import ImportGraphState


class ItemNameRecognitionNode(BaseNode):
    """商品名识别节点"""
    name : str = "item_name_rec_node"
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """商品名识别节点处理流程"""
        return state