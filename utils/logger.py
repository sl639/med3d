import logging
import os
from datetime import datetime

class Logger:
    """日志工具类，用于系统日志记录"""
    
    def __init__(self):
        # 创建日志目录
        log_dir = "logs"
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
            
        # 日志文件名（包含日期）
        date_str = datetime.now().strftime("%Y%m%d")
        log_file = os.path.join(log_dir, f"med3dvision_{date_str}.log")
        
        # 配置日志
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        
        self.logger = logging.getLogger("Med3DVision")
        
    def debug(self, message):
        """记录调试信息"""
        self.logger.debug(message)
        
    def info(self, message):
        """记录一般信息"""
        self.logger.info(message)
        
    def warning(self, message):
        """记录警告信息"""
        self.logger.warning(message)
        
    def error(self, message):
        """记录错误信息"""
        self.logger.error(message)
        
    def critical(self, message):
        """记录严重错误信息"""
        self.logger.critical(message)

# 创建全局日志实例
logger = Logger()
    