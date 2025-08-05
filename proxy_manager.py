#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代理IP管理器 - 支持代理池管理、轮换、验证
"""

import random
import time
import asyncio
import requests
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import logging
from urllib.parse import urlparse
import threading
from concurrent.futures import ThreadPoolExecutor
import json

@dataclass
class ProxyInfo:
    """代理信息数据类"""
    host: str
    port: int
    username: str = ""
    password: str = ""
    protocol: str = "http"  # http, https, socks5
    is_valid: bool = True
    last_check: float = 0
    success_count: int = 0
    fail_count: int = 0
    response_time: float = 0
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'host': self.host,
            'port': self.port,
            'username': self.username,
            'password': self.password,
            'protocol': self.protocol,
            'is_valid': self.is_valid,
            'last_check': self.last_check,
            'success_count': self.success_count,
            'fail_count': self.fail_count,
            'response_time': self.response_time
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'ProxyInfo':
        """从字典创建对象"""
        return cls(**data)
    
    def get_proxy_url(self) -> str:
        """获取代理URL"""
        if self.username and self.password:
            return f"{self.protocol}://{self.username}:{self.password}@{self.host}:{self.port}"
        else:
            return f"{self.protocol}://{self.host}:{self.port}"
    
    def get_proxy_dict(self) -> Dict[str, str]:
        """获取requests使用的代理字典"""
        proxy_url = self.get_proxy_url()
        return {
            'http': proxy_url,
            'https': proxy_url
        }

class ProxyManager:
    """代理IP管理器"""
    
    def __init__(self, proxy_file: str = "proxy-ips/proxy_list.txt"):
        self.proxy_file = Path(proxy_file)
        self.proxies: List[ProxyInfo] = []
        self.current_index = 0
        self.lock = threading.Lock()
        self.logger = self._setup_logger()
        self.check_interval = 300  # 5分钟检查一次
        self.max_fail_count = 3    # 最大失败次数
        self.last_load_time = 0
        
        # 测试URLs
        self.test_urls = [
            "http://httpbin.org/ip",
            "https://api.ipify.org?format=json",
            "http://ip-api.com/json",
        ]
        
        self.load_proxies()
        
    def _setup_logger(self) -> logging.Logger:
        """设置日志"""
        logger = logging.getLogger("ProxyManager")
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def load_proxies(self) -> None:
        """加载代理IP列表"""
        try:
            if not self.proxy_file.exists():
                self.logger.warning(f"代理文件不存在: {self.proxy_file}")
                return
            
            self.proxies.clear()
            
            with open(self.proxy_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                proxy = self._parse_proxy_line(line)
                if proxy:
                    self.proxies.append(proxy)
                else:
                    self.logger.warning(f"第{line_num}行代理格式错误: {line}")
            
            self.last_load_time = time.time()
            self.logger.info(f"加载了 {len(self.proxies)} 个代理")
            
            # 启动后台验证
            if self.proxies:
                threading.Thread(target=self._background_check, daemon=True).start()
                
        except Exception as e:
            self.logger.error(f"加载代理文件失败: {e}")
    
    def _parse_proxy_line(self, line: str) -> Optional[ProxyInfo]:
        """解析代理行"""
        try:
            # 格式1: protocol://username:password@host:port
            if '://' in line:
                parsed = urlparse(line)
                return ProxyInfo(
                    host=parsed.hostname,
                    port=parsed.port,
                    username=parsed.username or "",
                    password=parsed.password or "",
                    protocol=parsed.scheme
                )
            
            # 格式2: host:port:username:password
            elif line.count(':') >= 3:
                parts = line.split(':')
                return ProxyInfo(
                    host=parts[0],
                    port=int(parts[1]),
                    username=parts[2],
                    password=parts[3],
                    protocol="http"
                )
            
            # 格式3: host:port
            elif line.count(':') == 1:
                host, port = line.split(':')
                return ProxyInfo(
                    host=host,
                    port=int(port),
                    protocol="http"
                )
            
        except Exception as e:
            self.logger.error(f"解析代理失败: {line}, 错误: {e}")
        
        return None
    
    def get_proxy(self) -> Optional[ProxyInfo]:
        """获取下一个可用代理"""
        with self.lock:
            if not self.proxies:
                return None
            
            # 过滤有效代理
            valid_proxies = [p for p in self.proxies if p.is_valid]
            if not valid_proxies:
                return None
            
            # 按成功率和响应时间排序
            valid_proxies.sort(key=lambda p: (
                -p.success_count / max(p.success_count + p.fail_count, 1),
                p.response_time
            ))
            
            # 轮换选择
            self.current_index = (self.current_index + 1) % len(valid_proxies)
            return valid_proxies[self.current_index]
    
    def get_random_proxy(self) -> Optional[ProxyInfo]:
        """获取随机代理"""
        with self.lock:
            valid_proxies = [p for p in self.proxies if p.is_valid]
            if not valid_proxies:
                return None
            return random.choice(valid_proxies)
    
    def mark_proxy_success(self, proxy: ProxyInfo, response_time: float = 0) -> None:
        """标记代理成功"""
        with self.lock:
            proxy.success_count += 1
            proxy.response_time = response_time
            proxy.last_check = time.time()
            if proxy.fail_count > 0:
                proxy.fail_count = max(0, proxy.fail_count - 1)
    
    def mark_proxy_failure(self, proxy: ProxyInfo) -> None:
        """标记代理失败"""
        with self.lock:
            proxy.fail_count += 1
            proxy.last_check = time.time()
            
            if proxy.fail_count >= self.max_fail_count:
                proxy.is_valid = False
                self.logger.warning(f"代理失效: {proxy.host}:{proxy.port}")
    
    def check_proxy(self, proxy: ProxyInfo, timeout: int = 10) -> bool:
        """检查单个代理是否可用"""
        try:
            start_time = time.time()
            test_url = random.choice(self.test_urls)
            
            response = requests.get(
                test_url,
                proxies=proxy.get_proxy_dict(),
                timeout=timeout,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
            )
            
            response_time = time.time() - start_time
            
            if response.status_code == 200:
                self.mark_proxy_success(proxy, response_time)
                return True
            else:
                self.mark_proxy_failure(proxy)
                return False
                
        except Exception as e:
            self.logger.debug(f"代理检查失败 {proxy.host}:{proxy.port}: {e}")
            self.mark_proxy_failure(proxy)
            return False
    
    def _background_check(self) -> None:
        """后台检查代理可用性"""
        while True:
            try:
                if time.time() - self.last_load_time > 3600:  # 1小时重新加载
                    self.load_proxies()
                
                # 检查代理
                with ThreadPoolExecutor(max_workers=5) as executor:
                    futures = []
                    for proxy in self.proxies:
                        if time.time() - proxy.last_check > self.check_interval:
                            future = executor.submit(self.check_proxy, proxy)
                            futures.append(future)
                    
                    # 等待完成
                    for future in futures:
                        future.result()
                
                time.sleep(60)  # 1分钟检查一次
                
            except Exception as e:
                self.logger.error(f"后台检查出错: {e}")
                time.sleep(60)
    
    def get_stats(self) -> Dict:
        """获取代理统计信息"""
        with self.lock:
            valid_count = sum(1 for p in self.proxies if p.is_valid)
            total_success = sum(p.success_count for p in self.proxies)
            total_fail = sum(p.fail_count for p in self.proxies)
            
            return {
                'total_proxies': len(self.proxies),
                'valid_proxies': valid_count,
                'invalid_proxies': len(self.proxies) - valid_count,
                'total_success': total_success,
                'total_fail': total_fail,
                'success_rate': total_success / max(total_success + total_fail, 1) * 100
            }
    
    def get_proxy_list(self) -> List[Dict]:
        """获取代理列表"""
        with self.lock:
            return [proxy.to_dict() for proxy in self.proxies]
    
    def reload_proxies(self) -> None:
        """重新加载代理"""
        self.logger.info("重新加载代理列表...")
        self.load_proxies()
    
    def test_all_proxies(self) -> Dict:
        """测试所有代理"""
        self.logger.info("开始测试所有代理...")
        
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {executor.submit(self.check_proxy, proxy): proxy for proxy in self.proxies}
            
            results = {}
            for future in futures:
                proxy = futures[future]
                try:
                    is_valid = future.result()
                    results[f"{proxy.host}:{proxy.port}"] = is_valid
                except Exception as e:
                    results[f"{proxy.host}:{proxy.port}"] = False
                    self.logger.error(f"测试代理出错 {proxy.host}:{proxy.port}: {e}")
        
        return results

# 全局代理管理器实例
proxy_manager = ProxyManager()

def get_proxy_manager() -> ProxyManager:
    """获取代理管理器实例"""
    return proxy_manager

if __name__ == "__main__":
    # 测试代码
    manager = ProxyManager()
    print("代理统计:", manager.get_stats())
    
    proxy = manager.get_proxy()
    if proxy:
        print(f"获取代理: {proxy.get_proxy_url()}")
        print(f"测试代理: {manager.check_proxy(proxy)}")
    else:
        print("没有可用代理")
