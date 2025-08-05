#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MercadoLibre.com.mx 商品采集器
支持单个商品链接和类目链接批量采集
按照指定Excel模板格式输出数据
"""

import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time
import random
import re
import os
from datetime import datetime
from urllib.parse import urljoin, urlparse
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MercadoLibreScraper:
    """MercadoLibre商品采集器"""
    
    def __init__(self, headless=True, use_proxy=False, proxy_list=None):
        """
        初始化采集器
        
        Args:
            headless (bool): 是否使用无头模式
            use_proxy (bool): 是否使用代理
            proxy_list (list): 代理IP列表
        """
        self.headless = headless
        self.use_proxy = use_proxy
        self.proxy_list = proxy_list or []
        self.driver = None
        self.product_data = []
        
    def _setup_driver(self):
        """设置Chrome WebDriver - 增强反检测"""
        options = Options()
        
        if self.headless:
            options.add_argument("--headless=new")
        
        # 增强的反检测设置
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-web-security")
        options.add_argument("--disable-features=VizDisplayCompositor")
        options.add_argument("--disable-ipc-flooding-protection")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # 性能优化设置
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--disable-background-timer-throttling")
        options.add_argument("--disable-backgrounding-occluded-windows")
        options.add_argument("--disable-renderer-backgrounding")
        
        # 内存优化
        options.add_argument("--memory-pressure-off")
        options.add_argument("--max_old_space_size=4096")
        
        # 更真实的用户代理
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"
        ]
        options.add_argument(f"user-agent={random.choice(user_agents)}")
        
        # 代理设置
        if self.use_proxy and self.proxy_list:
            proxy = random.choice(self.proxy_list)
            options.add_argument(f"--proxy-server={proxy}")
            logger.info(f"使用代理: {proxy}")
        
        # 设置窗口大小，模拟真实用户
        window_sizes = ["1920,1080", "1366,768", "1536,864", "1440,900"]
        options.add_argument(f"--window-size={random.choice(window_sizes)}")
        
        try:
            # 尝试使用多种驱动初始化方式
            service = None
            driver_paths = [
                ChromeDriverManager().install(),
                "/usr/bin/chromedriver",
                "/usr/local/bin/chromedriver"
            ]
            
            for driver_path in driver_paths:
                try:
                    if driver_path and os.path.exists(driver_path):
                        service = Service(driver_path)
                        self.driver = webdriver.Chrome(service=service, options=options)
                        break
                except Exception as e:
                    logger.warning(f"驱动路径 {driver_path} 失败: {e}")
                    continue
            
            if not self.driver:
                # 最后尝试默认安装
                self.driver = webdriver.Chrome(options=options)
            
        except Exception as e:
            logger.error(f"Chrome驱动初始化失败: {e}")
            raise
        
        # 增强的反检测脚本
        stealth_scripts = [
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})",
            "Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]})",
            "Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']})",
            "Object.defineProperty(navigator, 'permissions', {get: () => ({query: () => Promise.resolve({state: 'granted'})})})",
            "window.chrome = {runtime: {}}",
            "Object.defineProperty(navigator, 'webkitTemporaryStorage', {get: () => ({queryUsageAndQuota: () => {}})})"
        ]
        
        for script in stealth_scripts:
            try:
                self.driver.execute_script(script)
            except Exception as e:
                logger.warning(f"反检测脚本执行失败: {e}")
        
        # 设置隐式等待
        self.driver.implicitly_wait(10)
        
        logger.info("✅ WebDriver 初始化完成（增强反检测版）")
        
    def _human_delay(self, min_seconds=1, max_seconds=3):
        """模拟人类操作延迟"""
        delay = random.uniform(min_seconds, max_seconds)
        time.sleep(delay)
        
    def _extract_product_images_enhanced(self):
        """
        强化的图片提取方法，专门处理懒加载问题
        """
        image_urls = []
        
        try:
            logger.info("开始强化图片提取...")
            
            # 1. 滚动页面触发懒加载
            self.driver.execute_script("window.scrollTo(0, 500);")
            self._human_delay(1, 2)
            self.driver.execute_script("window.scrollTo(0, 1000);")
            self._human_delay(1, 2)
            self.driver.execute_script("window.scrollTo(0, 0);")
            self._human_delay(2, 3)
            
            # 2. 尝试点击缩略图触发大图加载
            try:
                thumbnails = self.driver.find_elements(By.CSS_SELECTOR, 
                    '.ui-pdp-gallery__thumbnail img, .ui-pdp-thumbnails img, [data-testid="gallery"] img')
                for i, thumb in enumerate(thumbnails[:5]):  # 最多点击5个缩略图
                    try:
                        self.driver.execute_script("arguments[0].click();", thumb)
                        self._human_delay(0.5, 1)
                    except Exception:
                        continue
            except Exception as e:
                logger.warning(f"缩略图点击失败: {e}")
            
            # 3. 等待图片加载完成
            self._human_delay(3, 5)
            
            # 4. 多种策略提取图片URL
            extraction_strategies = [
                self._extract_images_strategy_1,  # 标准选择器
                self._extract_images_strategy_2,  # JavaScript执行
                self._extract_images_strategy_3,  # 深度搜索
            ]
            
            for strategy in extraction_strategies:
                try:
                    urls = strategy()
                    if urls:
                        # 过滤并合并URL
                        for url in urls:
                            if self._is_valid_image_url(url) and url not in image_urls:
                                image_urls.append(url)
                        
                        if len(image_urls) >= 3:  # 找到足够的图片就停止
                            break
                except Exception as e:
                    logger.warning(f"图片提取策略失败: {e}")
                    continue
            
            # 5. 图片URL优化（缩略图转高清图）
            optimized_urls = []
            for url in image_urls:
                optimized_url = self._optimize_image_url(url)
                optimized_urls.append(optimized_url)
            
            logger.info(f"成功提取到 {len(optimized_urls)} 张商品图片")
            for i, url in enumerate(optimized_urls[:5], 1):
                logger.info(f"图片 {i}: {url[:100]}...")
                
            return optimized_urls
            
        except Exception as e:
            logger.error(f"强化图片提取失败: {e}")
            return []
    
    def _extract_images_strategy_1(self):
        """策略1: 标准CSS选择器"""
        image_urls = []
        soup = BeautifulSoup(self.driver.page_source, 'html.parser')
        
        selectors = [
            '.ui-pdp-gallery__figure img',
            '[data-testid="gallery"] img', 
            '.ui-pdp-image img',
            '.ui-pdp-gallery img',
            '.item-gallery img',
            '.carousel-item img'
        ]
        
        for selector in selectors:
            images = soup.select(selector)
            for img in images:
                src = img.get('src') or img.get('data-src') or img.get('data-lazy') or img.get('data-original')
                if src:
                    image_urls.append(src)
        
        return image_urls
    
    def _extract_images_strategy_2(self):
        """策略2: JavaScript执行获取图片"""
        try:
            # 执行JavaScript获取所有图片URL
            js_script = """
            var images = [];
            var imgElements = document.querySelectorAll('img');
            for (var i = 0; i < imgElements.length; i++) {
                var img = imgElements[i];
                var src = img.src || img.getAttribute('data-src') || img.getAttribute('data-lazy');
                if (src && (src.includes('mlstatic') || src.includes('mercadolibre') || src.includes('mlu.mx'))) {
                    images.push(src);
                }
            }
            return images;
            """
            
            result = self.driver.execute_script(js_script)
            return result or []
        except Exception:
            return []
    
    def _extract_images_strategy_3(self):
        """策略3: 深度搜索所有图片元素"""
        try:
            img_elements = self.driver.find_elements(By.TAG_NAME, "img")
            image_urls = []
            
            for img in img_elements:
                try:
                    # 尝试多种属性
                    src = (img.get_attribute('src') or 
                           img.get_attribute('data-src') or 
                           img.get_attribute('data-lazy') or 
                           img.get_attribute('data-original') or
                           img.get_attribute('currentSrc'))
                    
                    if src:
                        image_urls.append(src)
                except Exception:
                    continue
                    
            return image_urls
        except Exception:
            return []
    
    def _is_valid_image_url(self, url):
        """检查是否是有效的图片URL"""
        if not url or not isinstance(url, str):
            return False
            
        # 过滤base64占位图片
        if url.startswith('data:image/'):
            return False
            
        # 过滤太小的图片（通常是icon）
        if any(size in url.lower() for size in ['1x1', '16x16', '32x32']):
            return False
            
        # 只保留MercadoLibre相关的图片
        valid_domains = ['mlstatic', 'mercadolibre', 'mlu.mx', 'ml.com']
        if not any(domain in url for domain in valid_domains):
            return False
            
        # 过滤明显的非商品图片
        invalid_indicators = ['logo', 'icon', 'sprite', 'button', 'arrow']
        if any(indicator in url.lower() for indicator in invalid_indicators):
            return False
            
        return True
    
    def _optimize_image_url(self, url):
        """优化图片URL，将缩略图转换为高清图"""
        if not url:
            return url
            
        # MercadoLibre图片尺寸转换规则
        size_mappings = {
            '-I.': '-O.',    # 缩略图 -> 原图
            '-S.': '-O.',    # 小图 -> 原图  
            '-M.': '-O.',    # 中图 -> 原图
            '-T.': '-O.',    # 微图 -> 原图
            '/I/': '/O/',    # 路径形式
            '/S/': '/O/',
            '/M/': '/O/',
            '_I.': '_O.',    # 下划线形式
            '_S.': '_O.',
            '_M.': '_O.',
        }
        
        optimized_url = url
        for old_size, new_size in size_mappings.items():
            if old_size in optimized_url:
                optimized_url = optimized_url.replace(old_size, new_size)
                break
        
        return optimized_url
    
    def _is_ofertas_page(self, url):
        """检测是否是Ofertas特价页面"""
        ofertas_indicators = [
            '/ofertas',
            'ofertas?',
            'offers',
            'deal',
            'promotion'
        ]
        
        return any(indicator in url.lower() for indicator in ofertas_indicators)
    
    def _extract_ofertas_links(self, ofertas_url, max_products=50):
        """
        专门针对Ofertas页面的商品链接提取
        """
        product_links = []
        
        try:
            logger.info(f"🎁 开始解析Ofertas页面: {ofertas_url}")
            
            self.driver.get(ofertas_url)
            self._human_delay(5, 7)  # Ofertas页面加载较慢
            
            # 增强的页面交互
            self._enhance_ofertas_page_interaction()
            
            # 多策略提取商品链接
            strategies = [
                self._extract_ofertas_strategy_1,
                self._extract_ofertas_strategy_2,
                self._extract_ofertas_strategy_3
            ]
            
            for i, strategy in enumerate(strategies, 1):
                try:
                    logger.info(f"🔍 执行Ofertas策略 {i}...")
                    links = strategy()
                    if links:
                        for link in links:
                            if len(product_links) >= max_products:
                                break
                            if self._is_valid_product_link(link) and link not in product_links:
                                product_links.append(link)
                                logger.info(f"✅ Ofertas找到商品链接 {len(product_links)}: {link[:80]}...")
                        
                        if len(product_links) >= max_products:
                            break
                            
                except Exception as e:
                    logger.warning(f"Ofertas策略 {i} 失败: {e}")
            
            logger.info(f"🎯 Ofertas页面总共找到 {len(product_links)} 个商品链接")
            return product_links
            
        except Exception as e:
            logger.error(f"❌ Ofertas页面解析失败: {e}")
            return []
    
    def _enhance_ofertas_page_interaction(self):
        """增强Ofertas页面交互"""
        try:
            logger.info("🔄 执行Ofertas页面特殊交互...")
            
            # 1. 多次滚动，Ofertas页面通常是懒加载
            for i in range(5):
                scroll_position = (i + 1) * 1000
                self.driver.execute_script(f"window.scrollTo(0, {scroll_position});")
                self._human_delay(2, 3)
            
            # 2. 尝试点击"查看更多"按钮
            more_buttons = [
                'button[data-testid="load-more"]',
                '.load-more-button',
                '[aria-label="Ver más"]',
                'button:contains("Ver más")',
                '.show-more-btn'
            ]
            
            for selector in more_buttons:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements[:3]:  # 最多点击3次
                        if element.is_displayed() and element.is_enabled():
                            self.driver.execute_script("arguments[0].click();", element)
                            self._human_delay(3, 5)
                            break
                except Exception:
                    continue
            
            # 3. 最终滚动到底部
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            self._human_delay(3, 5)
            
        except Exception as e:
            logger.warning(f"Ofertas页面交互失败: {e}")
    
    def _extract_ofertas_strategy_1(self):
        """Ofertas策略1: 专用选择器"""
        soup = BeautifulSoup(self.driver.page_source, 'html.parser')
        links = []
        
        # Ofertas页面专用选择器
        ofertas_selectors = [
            '.promotion-item a',
            '.deal-card a',
            '.offer-item a',
            '.promo-card a',
            '.deals-grid a',
            '.promotion-list a',
            'a[href*="/ofertas/"]',
            'a[href*="/deal/"]'
        ]
        
        for selector in ofertas_selectors:
            elements = soup.select(selector)
            for element in elements:
                href = element.get('href')
                if href:
                    links.append(href)
        
        return links
    
    def _extract_ofertas_strategy_2(self):
        """Ofertas策略2: 通用商品链接查找"""
        soup = BeautifulSoup(self.driver.page_source, 'html.parser')
        links = []
        
        # 通用选择器，适用于各种布局
        selectors = [
            'a[href*="/p/MLM"]',
            'a[href*="mercadolibre.com.mx/"]',
            '.ui-search-link',
            '.poly-card a',
            '.poly-component a'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            for element in elements:
                href = element.get('href')
                if href and ('/p/MLM' in href or '/articulo/' in href):
                    links.append(href)
        
        return links
    
    def _extract_ofertas_strategy_3(self):
        """Ofertas策略3: JavaScript深度搜索"""
        try:
            js_script = """
            var links = [];
            var allLinks = document.querySelectorAll('a[href]');
            
            for (var i = 0; i < allLinks.length; i++) {
                var href = allLinks[i].href;
                var element = allLinks[i];
                
                // 检查是否是商品链接
                if (href && (href.includes('/p/MLM') || href.includes('/articulo/'))) {
                    // 检查是否在商品容器中
                    var container = element.closest('.promotion-item, .deal-card, .offer-item, .poly-card, .ui-search-result');
                    if (container || href.includes('MLM')) {
                        links.push(href);
                    }
                }
            }
            
            return [...new Set(links)]; // 去重
            """
            
            result = self.driver.execute_script(js_script)
            return result or []
            
        except Exception as e:
            logger.warning(f"JavaScript搜索失败: {e}")
            return []
        
    def _extract_product_links(self, category_url, max_products=50):
        """
        强化的商品链接提取方法 - 多策略适配
        
        Args:
            category_url (str): 类目页面URL
            max_products (int): 最大采集商品数量
            
        Returns:
            list: 商品链接列表
        """
        product_links = []
        current_url = category_url
        page = 1
        
        logger.info(f"🚀 开始强化商品链接提取，目标数量: {max_products}")
        
        while len(product_links) < max_products and page <= 5:  # 限制最大页数
            logger.info(f"📄 正在采集第 {page} 页: {current_url[:100]}...")
            
            try:
                self.driver.get(current_url)
                self._human_delay(3, 5)
                
                # 增强的页面交互
                self._enhance_page_interaction()
                
                # 多策略提取商品链接
                page_links = self._extract_links_multi_strategy()
                
                # 过滤和添加链接
                for link in page_links:
                    if len(product_links) >= max_products:
                        break
                    if self._is_valid_product_link(link) and link not in product_links:
                        product_links.append(link)
                        logger.info(f"✅ 找到商品链接 {len(product_links)}: {link[:80]}...")
                
                if not page_links:
                    logger.warning(f"⚠️ 第 {page} 页未找到有效商品链接")
                    break
                
                # 查找下一页
                next_url = self._find_next_page_url()
                if next_url and next_url != current_url:
                    current_url = next_url
                    page += 1
                else:
                    logger.info("📋 已到达最后一页或无法找到下一页")
                    break
                    
            except Exception as e:
                logger.error(f"❌ 第 {page} 页采集失败: {e}")
                break
        
        logger.info(f"🎯 总共找到 {len(product_links)} 个商品链接")
        return product_links
    
    def _enhance_page_interaction(self):
        """增强的页面交互，提高采集成功率"""
        try:
            # 1. 滚动页面加载懒加载内容
            logger.info("🔄 执行页面交互优化...")
            
            # 缓慢滚动到页面底部
            total_height = self.driver.execute_script("return document.body.scrollHeight")
            current_height = 0
            
            while current_height < total_height:
                current_height += 500
                self.driver.execute_script(f"window.scrollTo(0, {current_height});")
                self._human_delay(0.5, 1)
                
                # 检查是否有新内容加载
                new_height = self.driver.execute_script("return document.body.scrollHeight")
                if new_height > total_height:
                    total_height = new_height
            
            # 2. 回到顶部
            self.driver.execute_script("window.scrollTo(0, 0);")
            self._human_delay(2, 3)
            
            # 3. 尝试关闭可能的弹窗
            self._close_popups()
            
        except Exception as e:
            logger.warning(f"页面交互优化失败: {e}")
    
    def _close_popups(self):
        """关闭可能的弹窗"""
        popup_selectors = [
            '.ui-pdp-modal__close',
            '.cookie-consent-banner-opt-out__action',
            '[data-testid="action:understood-button"]',
            '.andes-button--close',
            '[aria-label="close"]',
            '[aria-label="cerrar"]'
        ]
        
        for selector in popup_selectors:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                for element in elements:
                    if element.is_displayed():
                        element.click()
                        self._human_delay(0.5, 1)
                        break
            except Exception:
                continue
    
    def _extract_links_multi_strategy(self):
        """多策略提取商品链接"""
        all_links = []
        
        strategies = [
            self._extract_links_strategy_standard,
            self._extract_links_strategy_deep_search,
            self._extract_links_strategy_javascript
        ]
        
        for i, strategy in enumerate(strategies, 1):
            try:
                logger.info(f"🔍 执行策略 {i}...")
                links = strategy()
                if links:
                    all_links.extend(links)
                    logger.info(f"策略 {i} 找到 {len(links)} 个链接")
                else:
                    logger.warning(f"策略 {i} 未找到链接")
            except Exception as e:
                logger.warning(f"策略 {i} 执行失败: {e}")
        
        # 去重
        unique_links = list(dict.fromkeys(all_links))
        logger.info(f"📊 总计找到 {len(unique_links)} 个唯一链接")
        
        return unique_links
    
    def _extract_links_strategy_standard(self):
        """策略1: 标准选择器"""
        soup = BeautifulSoup(self.driver.page_source, 'html.parser')
        links = []
        
        # 更全面的选择器
        selectors = [
            'a.ui-search-link',
            'a[href*="/p/MLM"]',
            '.ui-search-result__content a',
            '.ui-search-item__title a',
            '.ui-search-result__content-wrapper a',
            '.ui-search-item a',
            'a[href*="mercadolibre.com.mx"][href*="/p/"]',
            '.poly-card a',
            '.poly-component a'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            for element in elements:
                href = element.get('href')
                if href:
                    links.append(href)
        
        return links
    
    def _extract_links_strategy_deep_search(self):
        """策略2: 深度搜索所有链接"""
        soup = BeautifulSoup(self.driver.page_source, 'html.parser')
        links = []
        
        # 搜索所有a标签
        all_links = soup.find_all('a', href=True)
        
        for link in all_links:
            href = link.get('href')
            if href and ('/p/MLM' in href or '/articulo/' in href):
                links.append(href)
        
        return links
    
    def _extract_links_strategy_javascript(self):
        """策略3: JavaScript提取"""
        try:
            js_script = """
            var links = [];
            var linkElements = document.querySelectorAll('a[href]');
            for (var i = 0; i < linkElements.length; i++) {
                var href = linkElements[i].href;
                if (href && (href.includes('/p/MLM') || href.includes('/articulo/'))) {
                    links.push(href);
                }
            }
            return links;
            """
            
            result = self.driver.execute_script(js_script)
            return result or []
        except Exception:
            return []
    
    def _is_valid_product_link(self, url):
        """检查是否是有效的商品链接"""
        if not url or not isinstance(url, str):
            return False
        
        # 确保是完整URL
        if url.startswith('/'):
            url = urljoin('https://www.mercadolibre.com.mx', url)
        
        # 必须包含商品标识
        if not ('/p/MLM' in url or '/articulo/' in url):
            return False
        
        # 过滤无效链接
        invalid_patterns = [
            'javascript:',
            'mailto:',
            '#',
            'void(0)',
            '/publicaciones/',
            '/ayuda/',
            '/seguridad/'
        ]
        
        for pattern in invalid_patterns:
            if pattern in url.lower():
                return False
        
        return True
    
    def _find_next_page_url(self):
        """查找下一页URL"""
        try:
            # 多种下一页选择器
            next_selectors = [
                'a.andes-pagination__link[title="Siguiente"]',
                'a[aria-label="Siguiente"]',
                'li.andes-pagination__button--next a',
                '.ui-search-pagination .ui-search-pagination-link[aria-label="Siguiente"]',
                'a[data-testid="pagination-next"]'
            ]
            
            for selector in next_selectors:
                try:
                    element = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if element and element.is_enabled():
                        next_url = element.get_attribute('href')
                        if next_url:
                            return next_url
                except Exception:
                    continue
            
            return None
        except Exception:
            return None
        
    def _extract_product_data(self, product_url):
        """
        从商品详情页提取数据
        
        Args:
            product_url (str): 商品详情页URL
            
        Returns:
            dict: 商品数据字典
        """
        try:
            self.driver.get(product_url)
            self._human_delay(2, 4)
            
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            
            # 初始化商品数据
            product_data = {
                '商品ID': '',
                '创建时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                '商品标题*': '',
                '商品属性*': '',
                '商品类型': '',
                '商品副标题': '',
                '商品描述': '',
                '简短描述': '',
                '内部商品名': '',
                'SEO标题': '',
                'SEO描述': '',
                'SEO URL Handle': '',
                'SEO关键词': '',
                '商品上架': 'True',
                '商品收税': 'False',
                '商品spu': '',
                '虚拟销量值': '',
                '跟踪库存': 'True',
                '库存规则*': 'deny',
                '专辑名称': '',
                '标签': '',
                '供应商名称': '',
                '款式1': '',
                '款式2': '',
                '款式3': '',
                '商品售价*': '',
                '商品原价': '',
                '商品SKU': '',
                '商品重量(kg)': '',
                '商品条形码': '',
                '商品库存': '',
                '商品图片*': '',
                '变体URL': product_url,
                '变体备注1': '',
                '变体备注2': ''
            }
            
            # 提取商品ID
            id_match = re.search(r'/p/MLM(\w+)', product_url)
            if id_match:
                product_data['商品ID'] = f"MLM{id_match.group(1)}"
                
            # 提取商品标题
            title_selectors = [
                'h1.ui-pdp-title',
                'h1[data-testid="title"]',
                '.ui-pdp-title',
                'h1.item-title'
            ]
            
            for selector in title_selectors:
                title_element = soup.select_one(selector)
                if title_element:
                    title = title_element.get_text(strip=True)
                    product_data['商品标题*'] = title
                    product_data['SEO标题'] = title
                    product_data['内部商品名'] = title
                    break
                    
            # 提取价格
            price_selectors = [
                '.andes-money-amount__fraction',
                '.price-tag-fraction',
                '.ui-pdp-price__figure .andes-money-amount__fraction',
                '.notranslate'
            ]
            
            for selector in price_selectors:
                price_elements = soup.select(selector)
                for price_element in price_elements:
                    price_text = price_element.get_text(strip=True)
                    if price_text and price_text.replace(',', '').replace('.', '').isdigit():
                        product_data['商品售价*'] = price_text
                        break
                if product_data['商品售价*']:
                    break
                    
            # 提取商品描述
            desc_selectors = [
                '.ui-pdp-description__content',
                '[data-testid="description"]',
                '.item-description',
                '.ui-pdp-description p'
            ]
            
            for selector in desc_selectors:
                desc_element = soup.select_one(selector)
                if desc_element:
                    description = desc_element.get_text(strip=True)
                    product_data['商品描述'] = description[:500]  # 限制长度
                    product_data['简短描述'] = description[:100]
                    product_data['SEO描述'] = description[:160]
                    break
                    
            # 提取商品图片 - 强化懒加载处理
            image_urls = self._extract_product_images_enhanced()
                        
            if image_urls:
                # 保存完整的图片URL列表，export_to_excel方法会用英文逗号分隔
                product_data['商品图片*'] = image_urls
                
            # 提取商品属性/规格
            specs = []
            spec_selectors = [
                '.andes-table tr',
                '.ui-pdp-specs__table tr',
                '.item-specs tr'
            ]
            
            for selector in spec_selectors:
                rows = soup.select(selector)
                for row in rows:
                    key_elem = row.select_one('th, .spec-key')
                    value_elem = row.select_one('td, .spec-value')
                    
                    if key_elem and value_elem:
                        key = key_elem.get_text(strip=True)
                        value = value_elem.get_text(strip=True)
                        if key and value:
                            specs.append(f"{key}: {value}")
                            
                            # 特殊字段映射
                            if 'SKU' in key.upper():
                                product_data['商品SKU'] = value
                            elif 'PESO' in key.upper() or 'WEIGHT' in key.upper():
                                weight_match = re.search(r'(\d+\.?\d*)', value)
                                if weight_match:
                                    product_data['商品重量(kg)'] = weight_match.group(1)
                            elif 'CÓDIGO' in key.upper() or 'BARCODE' in key.upper():
                                product_data['商品条形码'] = value
                                
            if specs:
                product_data['商品属性*'] = '; '.join(specs[:5])  # 限制属性数量
                
            # 提取库存信息
            stock_selectors = [
                '[data-testid="stock"]',
                '.ui-pdp-stock-information',
                '.item-stock'
            ]
            
            for selector in stock_selectors:
                stock_elem = soup.select_one(selector)
                if stock_elem:
                    stock_text = stock_elem.get_text(strip=True)
                    stock_match = re.search(r'(\d+)', stock_text)
                    if stock_match:
                        product_data['商品库存'] = stock_match.group(1)
                    break
                    
            logger.info(f"成功提取商品数据: {product_data['商品标题*'][:50]}...")
            return product_data
            
        except Exception as e:
            logger.error(f"提取商品数据时出错 {product_url}: {e}")
            return None
            
    def scrape_single_product(self, product_url):
        """
        采集单个商品
        
        Args:
            product_url (str): 商品URL
            
        Returns:
            dict: 商品数据
        """
        if not self.driver:
            self._setup_driver()
            
        logger.info(f"开始采集单个商品: {product_url}")
        product_data = self._extract_product_data(product_url)
        
        if product_data:
            self.product_data.append(product_data)
            
        return product_data
        
    def scrape_category(self, category_url, max_products=50):
        """
        采集类目商品
        
        Args:
            category_url (str): 类目URL
            max_products (int): 最大采集数量
            
        Returns:
            list: 商品数据列表
        """
        if not self.driver:
            self._setup_driver()
            
        logger.info(f"🚀 开始采集类目商品: {category_url}, 数量: {max_products}")
        
        # 特殊页面检测和处理
        if self._is_ofertas_page(category_url):
            logger.info("🎁 检测到Ofertas特价页面，使用专用解析器")
            product_links = self._extract_ofertas_links(category_url, max_products)
        else:
            logger.info("📋 使用标准页面解析器")
            # 第一步：提取商品链接
            product_links = self._extract_product_links(category_url, max_products)
        
        if not product_links:
            logger.warning("未找到任何商品链接")
            return []
            
        # 第二步：采集每个商品的详细信息
        scraped_count = 0
        for i, product_url in enumerate(product_links, 1):
            logger.info(f"正在采集商品 {i}/{len(product_links)}: {product_url[:80]}...")
            
            product_data = self._extract_product_data(product_url)
            if product_data:
                self.product_data.append(product_data)
                scraped_count += 1
                
            # 随机延迟，避免触发反爬虫
            self._human_delay(2, 5)
            
        logger.info(f"类目采集完成，成功采集 {scraped_count} 个商品")
        return self.product_data[-scraped_count:] if scraped_count > 0 else []
        
    def export_to_excel(self, filename=None):
        """
        导出数据到Excel文件
        按照用户指定的格式：保留第二行字段说明，图片URL用英文逗号分隔
        
        Args:
            filename (str): 输出文件名
            
        Returns:
            str: 生成的文件路径
        """
        if not self.product_data:
            logger.warning("没有数据可导出")
            return None
            
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'mercadolibre_products_{timestamp}.xlsx'
            
        output_path = f'/workspace/{filename}'
        
        # 使用openpyxl创建工作簿，确保精确控制格式
        import openpyxl
        from openpyxl import Workbook
        
        wb = Workbook()
        ws = wb.active
        
        # 按照模板字段顺序定义列
        template_columns = [
            '商品ID', '创建时间', '商品标题*', '商品属性*', '商品类型', '商品副标题',
            '商品描述', '简短描述', '内部商品名', 'SEO标题', 'SEO描述', 'SEO URL Handle',
            'SEO关键词', '商品上架', '商品收税', '商品spu', '虚拟销量值', '跟踪库存',
            '库存规则*', '专辑名称', '标签', '供应商名称', '款式1', '款式2', '款式3',
            '商品售价*', '商品原价', '商品SKU', '商品重量(kg)', '商品条形码', '商品库存',
            '商品图片*', '变体URL', '变体备注1', '变体备注2'
        ]
        
        # 第一行：写入列标题
        for col_idx, col_name in enumerate(template_columns, 1):
            ws.cell(row=1, column=col_idx, value=col_name)
        
        # 第二行：写入字段说明（不可删除）
        field_descriptions = {
            '商品ID': '（此行导入时不可删除 ）商品 ID 是系统生成的唯一标识符，新增商品无需填写',
            '创建时间': '创建时间的时区为当前店铺设置的时区',
            '商品标题*': '最多250字符(同一商品的子款式标题与商品标题需一致，且中间请勿插入其他商品)',
            '商品属性*': '1.多款式商品：同一个商品的首行标题填入「M」（商品主体)；同一个商品的非首行标题填入「P」(子款式)；\n2.单一款式商品（Single）：填入「S」',
            '商品类型': '最多60字符',
            '商品副标题': '最多250字符',
            '商品描述': '上传不带样式，若需要样式，则输入html代码',
            '简短描述': '最多2000字符',
            '内部商品名': '最多支持输入250字符',
            'SEO标题': '最多2048字符',
            'SEO描述': '最多2048字符',
            'SEO URL Handle': '最多支持输入255字符（SEO URL Handle只能包含字母数字和短划线，并且在每个商品中必须是唯一的）',
            'SEO关键词': '最多2048字符',
            '商品上架': '默认为True',
            '商品收税': '默认为True',
            '商品spu': '最多支持输入250字符',
            '虚拟销量值': '填写数字',
            '跟踪库存': '默认为True',
            '库存规则*': '"1.当商品属性为M（商品主体）或S（单一款式商品）时，此行必须填入「Title」；\n2.当商品属性为P（子款式）时，此行根据子款式选择Option1、Option2、Option3（当其中一个子款式填入Option1时，同商品的所有子款式都必须按规律填入）"',
            '专辑名称': '最多支持输入250字符',
            '标签': '标签之间使用英文逗号隔开',
            '供应商名称': '最多支持输入250字符',
            '款式1': '最多支持输入250字符',
            '款式2': '最多支持输入250字符',
            '款式3': '最多支持输入250字符',
            '商品售价*': '"1.当商品属性为M（商品主体）或S（单一款式商品）时，必须填写价格；\n2.当商品属性为P（子款式）时，子款式价格≥商品主体价格"',
            '商品原价': '比较价格必须大于销售价格',
            '商品SKU': '最多支持输入250字符',
            '商品重量(kg)': '填写数字',
            '商品条形码': '条形码在每个商品中必须是唯一的',
            '商品库存': '填写数字',
            '商品图片*': '1.商品属性为M(商品主体)与S(单一款式商品)的行都必须至少填入一个图片URL，支持填多个URL并用「英文逗号」隔开，默认填入的首个URL为商品主图URL\n2.商品属性为P(子款式)的行仅支持一个URL，填入多个时默认导入第一个，若不填入，则默认不需要图片\n3.同一商品的部分子款式上传图片，则其余款式也需要上传，否则默认填入商品主图',
            '变体URL': '最多支持输入2048字符',
            '变体备注1': '最多支持输入250字符',
            '变体备注2': '最多支持输入250字符'
        }
        
        for col_idx, col_name in enumerate(template_columns, 1):
            description = field_descriptions.get(col_name, '')
            ws.cell(row=2, column=col_idx, value=description)
        
        # 从第三行开始写入商品数据
        for row_idx, product in enumerate(self.product_data, 3):
            for col_idx, col_name in enumerate(template_columns, 1):
                value = product.get(col_name, '')
                
                # 特殊处理图片字段：如果是列表，用英文逗号分隔
                if col_name == '商品图片*' and isinstance(value, list):
                    # 过滤掉base64图片和空值
                    valid_images = []
                    for img_url in value:
                        if img_url and isinstance(img_url, str):
                            # 过滤掉base64占位图片
                            if not img_url.startswith('data:image/'):
                                valid_images.append(img_url)
                    
                    # 用英文逗号分隔多个图片URL
                    value = ','.join(valid_images) if valid_images else ''
                
                ws.cell(row=row_idx, column=col_idx, value=value)
        
        # 保存文件
        wb.save(output_path)
        
        logger.info(f"数据已导出到: {output_path}")
        logger.info(f"共导出 {len(self.product_data)} 个商品")
        logger.info("✅ Excel格式已符合要求：保留了第二行字段说明，图片URL用英文逗号分隔")
        
        return output_path
        
    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            logger.info("浏览器已关闭")


def main():
    """主函数 - 使用示例"""
    # 初始化采集器
    scraper = MercadoLibreScraper(headless=True)
    
    try:
        # 示例1：采集单个商品
        # product_url = "https://www.mercadolibre.com.mx/laptop-hp-255-g10-amd-ryzen-3-7320u-8gb-256gb-ssd-156-color-gris/p/MLM51633672"
        # scraper.scrape_single_product(product_url)
        
        # 示例2：采集类目商品（前10个）
        category_url = "https://listado.mercadolibre.com.mx/laptop"
        scraper.scrape_category(category_url, max_products=10)
        
        # 导出到Excel
        excel_file = scraper.export_to_excel()
        print(f"采集完成！文件已保存到: {excel_file}")
        
    except Exception as e:
        logger.error(f"采集过程中出错: {e}")
    finally:
        scraper.close()


if __name__ == "__main__":
    main()
