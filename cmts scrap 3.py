import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from bs4 import BeautifulSoup
import re

def setup_driver():
    """设置Selenium WebDriver"""
    options = webdriver.ChromeOptions()
    # 开发阶段可以先禁用无头模式以便观察
    options.add_argument('--headless')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1920,1080')
    options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
    
    try:
        driver = webdriver.Chrome(options=options)
        return driver
    except WebDriverException as e:
        print(f"无法启动WebDriver: {e}")
        print("请确保已安装正确版本的ChromeDriver")
        return None

def get_page_content_hash(driver):
    """获取当前页面内容的哈希值，用于检测页面是否更新"""
    try:
        # 获取展商表格的内容作为页面状态的标识
        table_content = driver.find_element(By.CSS_SELECTOR, "table tbody").text
        return hash(table_content)
    except:
        # 如果无法获取表格内容，使用页面源代码的哈希值
        return hash(driver.page_source)

def get_all_exhibitor_links(driver):
    """获取所有展商的链接"""
    if not driver:
        return []
    
    print("正在访问展商列表页面...")
    try:
        driver.get("https://cmts2025.smallworldlabs.com/exhibitors")
        
        # 增加等待时间并尝试多种等待条件
        try:
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "table tbody tr"))
            )
        except TimeoutException:
            print("页面加载超时，尝试刷新...")
            driver.refresh()
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "table tbody tr"))
            )
        
        exhibitor_links = []
        page_count = 1
        max_pages = 10  # 设置最大页数限制，防止无限循环
        consecutive_no_change = 0  # 连续未更新次数
        
        while page_count <= max_pages:
            print(f"正在处理第 {page_count} 页...")
            
            # 等待页面内容加载
            time.sleep(3)
            
            # 获取当前页的所有展商行
            try:
                exhibitor_rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
                print(f"找到 {len(exhibitor_rows)} 个展商")
            except NoSuchElementException:
                print("未找到展商行")
                exhibitor_rows = []
            
            # 如果当前页没有展商，可能已到达最后一页
            if not exhibitor_rows:
                print("当前页没有展商，可能已到达最后一页")
                break
            
            current_page_hash = get_page_content_hash(driver)
            
            for row in exhibitor_rows:
                try:
                    # 获取展商名称和链接
                    name_element = row.find_element(By.CSS_SELECTOR, "td:nth-child(2) a")
                    name = name_element.text
                    link = name_element.get_attribute("href")
                    
                    # 检查是否已经处理过这个链接（避免重复）
                    existing_links = [e['link'] for e in exhibitor_links]
                    if link in existing_links:
                        print(f"检测到重复链接: {link}，跳过")
                        continue
                    
                    # 获取展位号
                    try:
                        booth_element = row.find_element(By.CSS_SELECTOR, "td:nth-child(3) a")
                        booth = booth_element.text
                    except NoSuchElementException:
                        booth = "N/A"
                    
                    exhibitor_links.append({
                        'name': name,
                        'booth': booth,
                        'link': link
                    })
                except Exception as e:
                    print(f"处理展商行时出错: {e}")
                    continue
            
            # 如果不是最后一页，尝试翻页
            if page_count < max_pages:
                try:
                    # 记录当前页面状态
                    previous_hash = get_page_content_hash(driver)
                    
                    # 尝试找到下一页按钮
                    next_button = driver.find_element(By.CLASS_NAME, "pager-right-next")
                    
                    # 检查下一页按钮是否可点击
                    if not next_button.is_enabled() or "disabled" in next_button.get_attribute("class"):
                        print("下一页按钮不可点击，已到达最后一页")
                        break
                    
                    # 点击下一页按钮
                    driver.execute_script("arguments[0].click();", next_button)
                    
                    # 等待页面加载
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "table tbody tr"))
                    )
                    
                    # 等待页面稳定
                    time.sleep(2)
                    
                    # 检查页面是否真正更新
                    current_hash = get_page_content_hash(driver)
                    if current_hash == previous_hash:
                        consecutive_no_change += 1
                        print(f"页面内容未更新 ({consecutive_no_change}/3)")
                        
                        # 如果连续3次页面未更新，认为已到达最后一页
                        if consecutive_no_change >= 3:
                            print("连续多次页面未更新，已到达最后一页")
                            break
                    else:
                        consecutive_no_change = 0  # 重置计数器
                        page_count += 1
                        print(f"成功翻页到第 {page_count} 页")
                    
                except NoSuchElementException:
                    print("未找到下一页按钮，可能已到达最后一页")
                    break
                except TimeoutException:
                    print("页面加载超时，可能已到达最后一页")
                    consecutive_no_change += 1
                    if consecutive_no_change >= 3:
                        break
                except Exception as e:
                    print(f"翻页时出错: {e}")
                    consecutive_no_change += 1
                    if consecutive_no_change >= 3:
                        break
            else:
                print("已达到最大页数限制")
                break
                
        return exhibitor_links
    
    except Exception as e:
        print(f"获取展商列表时出错: {e}")
        return []

def get_exhibitor_details(driver, exhibitor_link):
    """获取单个展商的详细信息，包括Phone和Address"""
    if not driver:
        return None
    
    try:
        print(f"访问展商详情页: {exhibitor_link['link']}")
        driver.get(exhibitor_link['link'])
        
        # 等待页面加载
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CLASS_NAME, "tab-pane"))
            )
        except TimeoutException:
            print("详情页加载超时，尝试继续解析")
        
        # 使用BeautifulSoup解析页面
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # 提取公司名称
        name = exhibitor_link['name']
        
        # 提取展位号
        booth = exhibitor_link['booth']
        
        # 提取公司描述和网站信息
        what_we_do = "N/A"
        website = "N/A"
        
        # 查找活动的tab-pane
        active_tab = soup.find('div', class_='tab-pane show active', role='tabpanel')
        
        if active_tab:
            # 查找所有信息行
            info_rows = active_tab.find_all('div', class_='row small no-gutters mb-3')
            
            for row in info_rows:
                # 获取标签文本
                label_div = row.find('div', class_='text-secondary')
                if not label_div:
                    continue
                
                label = label_div.get_text(strip=True)
                
                # 获取值
                value_div = row.find('div', class_='profileResponse')
                if not value_div:
                    continue
                
                if label == 'Name':
                    name = value_div.get_text(strip=True)
                elif label == 'What We Do':
                    what_we_do = value_div.get_text(strip=True)
                elif label == 'Website':
                    # 检查是否有链接
                    link = value_div.find('a')
                    if link and link.has_attr('href'):
                        website = link['href']
                    else:
                        website = value_div.get_text(strip=True)
        
        # 初始化联系信息
        phone = "N/A"
        address = "N/A"
        social_media = {}
        
        # 尝试查找Contact标签页
        contact_tab_id = None
        for tab in soup.find_all('a', class_='nav-link'):
            if 'Contact' in tab.get_text():
                contact_tab_id = tab.get('href', '').replace('#', '')
                break
        
        if contact_tab_id:
            contact_tab = soup.find('div', id=contact_tab_id)
            if contact_tab:
                contact_rows = contact_tab.find_all('div', class_='row small no-gutters mb-3')
                for row in contact_rows:
                    label_div = row.find('div', class_='text-secondary')
                    if not label_div:
                        continue
                    
                    label = label_div.get_text(strip=True)
                    value_div = row.find('div', class_='profileResponse')
                    if not value_div:
                        continue
                    
                    # 提取电话
                    if label == 'Phone':
                        phone = value_div.get_text(strip=True)
                    
                    # 提取地址
                    elif label == 'Address':
                        # 获取所有文本内容，包括换行
                        address_lines = []
                        for string in value_div.stripped_strings:
                            address_lines.append(string)
                        address = ", ".join(address_lines)
                    
                    # 提取社交媒体
                    elif label in ['Facebook', 'Instagram', 'LinkedIn', 'Twitter (X)']:
                        link = value_div.find('a')
                        if link and link.has_attr('href'):
                            social_media[label] = link['href']
        
        # 提取成员列表
        members = []
        member_items = soup.select('.card.clickable_card[data-item-id]')
        for member in member_items:
            member_name = member.select_one('.generic-option-link')
            if member_name:
                members.append(member_name.get_text(strip=True))
        
        return {
            'name': name,
            'booth': booth,
            'description': what_we_do,
            'website': website,
            'phone': phone,  # 新增电话字段
            'address': address,  # 新增地址字段
            'social_media': social_media,
            'members': ", ".join(members) if members else "N/A"
        }
    
    except Exception as e:
        print(f"获取展商详情时出错 ({exhibitor_link['name']}): {e}")
        return None

def scrape_all_exhibitors():
    """爬取所有展商信息"""
    driver = setup_driver()
    if not driver:
        print("无法启动WebDriver，请检查配置")
        return []
    
    all_exhibitors_data = []
    
    try:
        # 第一步：获取所有展商链接
        exhibitor_links = get_all_exhibitor_links(driver)
        print(f"找到 {len(exhibitor_links)} 个展商")
        
        # 第二步：获取每个展商的详细信息
        for i, exhibitor_link in enumerate(exhibitor_links, 1):
            print(f"正在处理展商 {i}/{len(exhibitor_links)}: {exhibitor_link['name']}")
            
            details = get_exhibitor_details(driver, exhibitor_link)
            if details:
                # 合并基本信息与详细信息
                result = {
                    'name': exhibitor_link['name'],
                    'booth': exhibitor_link['booth'],
                    'link': exhibitor_link['link'],
                    **details
                }
                all_exhibitors_data.append(result)
            
            # 添加延迟，避免请求过于频繁
            time.sleep(2)
    
    except Exception as e:
        print(f"爬取过程中出错: {e}")
    
    finally:
        if driver:
            driver.quit()
    
    return all_exhibitors_data

def save_to_csv(data, filename="cmts2025_exhibitors.csv"):
    """将数据保存到CSV文件"""
    if not data:
        print("没有数据可保存")
        return
    
    # 准备CSV列名 - 添加phone和address字段
    fieldnames = [
        'name', 'booth', 'link', 'description', 'website', 
        'phone', 'address',  # 新增字段
        'facebook', 'instagram', 'linkedin', 'twitter', 'members'
    ]
    
    try:
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for exhibitor in data:
                # 提取社交媒体信息
                social = exhibitor.get('social_media', {})
                facebook = social.get('Facebook', 'N/A')
                instagram = social.get('Instagram', 'N/A')
                linkedin = social.get('LinkedIn', 'N/A')
                twitter = social.get('Twitter (X)', 'N/A')
                
                # 写入行数据 - 添加phone和address
                writer.writerow({
                    'name': exhibitor.get('name', 'N/A'),
                    'booth': exhibitor.get('booth', 'N/A'),
                    'link': exhibitor.get('link', 'N/A'),
                    'description': exhibitor.get('description', 'N/A'),
                    'website': exhibitor.get('website', 'N/A'),
                    'phone': exhibitor.get('phone', 'N/A'),  # 新增
                    'address': exhibitor.get('address', 'N/A'),  # 新增
                    'facebook': facebook,
                    'instagram': instagram,
                    'linkedin': linkedin,
                    'twitter': twitter,
                    'members': exhibitor.get('members', 'N/A')
                })
        
        print(f"数据已保存到 {filename}")
        return True
    except Exception as e:
        print(f"保存CSV文件时出错: {e}")
        return False

if __name__ == "__main__":
    print("开始爬取CMTS 2025展商信息...")
    exhibitor_data = scrape_all_exhibitors()
    
    if exhibitor_data:
        print(f"成功获取 {len(exhibitor_data)} 个展商信息")
        save_to_csv(exhibitor_data)
    else:
        print("未能获取展商数据")
    
    print("爬取完成！")
