"""
   导入 流程的保存数据到Milvus数据库节点：

"""
from knowledge.processor.import_process.base import BaseNode, T
from knowledge.processor.import_process.state import ImportGraphState


class ImportMilvusNode(BaseNode):
    """保存数据到Milvus数据库节点"""
    name : str = "import_milvus_node"
    def process(self, state: ImportGraphState) -> ImportGraphState|dict:
        """保存数据到Milvus数据库节点任务处理流程"""
        return state