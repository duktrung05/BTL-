import sys
sys.path.insert(0,'/tmp/btl_pdf_libs')
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from pathlib import Path
F='/usr/share/fonts/truetype/liberation/'
for n,f in [('R','LiberationSans-Regular.ttf'),('B','LiberationSans-Bold.ttf'),('M','LiberationMono-Regular.ttf')]: pdfmetrics.registerFont(TTFont(n,F+f))
pdfmetrics.registerFontFamily('R',normal='R',bold='B',italic='R',boldItalic='B')
W,H=842,595
out=Path('output/pdf/bao_cao_luong_xu_ly_btl.pdf')
c=canvas.Canvas(str(out),pagesize=(W,H))
c.setTitle('BTL | Luồng xử lý dữ liệu và vận hành')
c.setAuthor('Báo cáo dự án BTL')
navy='#102D40'; muted='#516575'; teal='#087F8C'; blue='#2671B8'; orange='#B76C17'; light='#EDF4F6'
def rect(x,y,w,h,fill,r=10,stroke=None):
 c.setFillColor(HexColor(fill)); c.setStrokeColor(HexColor(stroke or fill)); c.roundRect(x,H-y-h,w,h,r,fill=1,stroke=bool(stroke))
def txt(x,y,s,size=12,color=navy,font='R'):
 c.setFillColor(HexColor(color)); c.setFont(font,size); c.drawString(x,H-y-size,s)
def para(x,y,w,s,size=12,color=navy,center=False):
 p=Paragraph(s,ParagraphStyle('p',fontName='R',fontSize=size,leading=size*1.28,textColor=HexColor(color),alignment=TA_CENTER if center else 0))
 _,h=p.wrap(w,500); p.drawOn(c,x,H-y-h); return h

def arrow(x1,y1,x2,y2,color=teal):
 from math import atan2,cos,sin,pi
 c.setStrokeColor(HexColor(color)); c.setFillColor(HexColor(color)); c.setLineWidth(1.7)
 c.line(x1,H-y1,x2,H-y2); a=atan2(y2-y1,x2-x1)
 p=c.beginPath(); p.moveTo(x2,H-y2)
 for d in [-.48,.48]: p.lineTo(x2-7*cos(a+d),H-(y2-7*sin(a+d)))
 p.close(); c.drawPath(p,fill=1,stroke=0)
def card(x,y,w,h,num,title,body,foot=None,color=teal):
 rect(x,y,w,h,'#FFFFFF',stroke='#D9E4E9')
 rect(x+12,y+12,27,24,color,5); txt(x+19,y+15,num,12,'#FFFFFF','B')
 txt(x+48,y+15,title,14,navy,'B')
 para(x+14,y+49,w-28,body,12)
 if foot: txt(x+14,y+h-25,foot,10,muted,'M')
def header(n,title,sub):
 rect(0,0,W,H,'#F7FAFC',0)
 txt(32,20,'BTL / PHÂN LOẠI TÓM TẮT Y KHOA',10,teal,'B')
 txt(32,45,title,26,navy,'B'); txt(32,82,sub,12,muted)
 c.setStrokeColor(HexColor('#D9E4E9')); c.line(32,43,W-32,43)
 txt(32,561,'Kiểm chứng: 12/11/2026  •  Sơ đồ từ mã nguồn và kết quả trong dự án',9,muted)
 txt(754,559,f'0{n} / 03',11,teal,'B')
def label(x,y,s): txt(x,y,s,10,teal,'B')

header(1,'01  Dữ liệu được chuẩn bị thế nào?','Từ dữ liệu gốc đến bộ tài liệu dùng để học và kiểm tra.')
xs=[32,232,432,632]
card(xs[0],120,178,145,'1','TẢI DỮ LIỆU','Hai tệp nguồn<br/><b>14.438 bản ghi</b><br/>5 nhóm bệnh','make download')
card(xs[1],120,178,145,'2','CHUẨN HÓA','Gọn khoảng trắng<br/>Kiểm tra nhãn, độ dài<br/>Tiêu đề lấy từ phần đầu','make prepare')
card(xs[2],120,178,145,'3','LỌC NỘI DUNG','Kiểm tra trùng lặp<br/>Loại nhóm nhiều nhãn<br/><b>Còn 8.298 bản ghi</b>','make prepare')
card(xs[3],120,178,145,'4','CHỌN & CHIA','Tối đa 1.000 bài/nhóm<br/>Chia gần 70 / 15 / 15<br/><b>Giữ 4.699 bài</b>','make prepare')
for x in [210,410,610]: arrow(x+3,191,x+19,191)
label(32,285,'VÍ DỤ MINH HỌA QUY TẮC')
rect(32,307,378,180,'#FFFFFF',stroke='#D9E4E9')
txt(48,321,'Trước',11,muted,'B'); txt(228,321,'Sau',11,teal,'B')
para(48,348,158,'“heart&#160;&#160;&#160;disease”',12); arrow(193,358,217,358); para(228,348,165,'“heart disease”',12)
para(48,382,158,'Cùng nội dung<br/>nhãn A + nhãn B',12); arrow(193,399,217,399); para(228,382,165,'Loại cả nhóm<br/>không chọn tùy ý',12)
para(48,432,340,'Đã loại <b>6.140 bản ghi</b> có nhãn xung đột.<br/>Thêm 3.599 bản ghi không được chọn do giới hạn quy mô.',11,muted)
label(432,285,'BA TẬP CÓ VAI TRÒ RIÊNG')
for y,n,t,col in [(307,'3.289','Học: tìm quy luật',teal),(365,'704','Chọn cách làm tốt nhất',blue),(423,'706','Kiểm tra cuối',orange)]:
 rect(432,y,378,48,'#FFFFFF',stroke='#D9E4E9'); txt(448,y+10,n,21,col,'B'); txt(535,y+15,t,13)
rect(32,503,778,37,'#E5F2EF',7)
para(45,513,752,'<b>make audit:</b> kiểm tra mã, trường dữ liệu và trùng giữa các tập. Đã đạt. Nhóm tiêu hóa có 699 bài.',11)
c.showPage()

header(2,'02  Máy học và được chấm điểm ra sao?','Ví dụ dễ hiểu: học bài → thi thử để chọn phương án → thi cuối.')
card(32,120,240,132,'1','VĂN BẢN → CON SỐ','Đếm từ hoặc chấm trọng số từ.<br/>Ví dụ: “heart”, “brain” trở thành<br/>các dấu hiệu để phân biệt bài.','simple_ml.py')
card(301,120,240,132,'2','THỬ 27 CẤU HÌNH','3 cách biểu diễn văn bản<br/>× 3 mức lọc từ hiếm<br/>× 3 mức điều chỉnh xác suất','make train')
card(570,120,240,132,'3','CHỌN TRÊN 704 BÀI','So điểm tổng hợp của 5 nhóm.<br/><b>Chọn NB-2: TF-IDF từ đơn</b><br/>min_df = 2; alpha = 0,1','nb_experiments.json')
arrow(277,186,295,186); arrow(546,186,564,186)
label(32,267,'SAU KHI CHỌN CẤU HÌNH')
rect(32,298,240,93,'#E7F2F4'); txt(48,312,'HỌC LẠI',11,teal,'B'); txt(48,335,'3.993 tài liệu',23,navy,'B'); txt(48,367,'Tập học + tập chọn phương án',11,muted)
rect(301,298,240,93,'#EAF0F8'); txt(317,312,'LƯU MÔ HÌNH',11,blue,'B'); txt(317,337,'Dùng lại khi dự đoán',18,navy,'B'); txt(317,367,'naive_bayes_model.pkl',10,muted,'M')
rect(570,298,240,93,'#FFF1DE'); txt(586,312,'CHẤM TRÊN 706 BÀI',11,orange,'B'); txt(586,335,'77,76% đúng',23,navy,'B'); txt(586,367,'549 đúng / 157 sai',12,muted)
arrow(277,343,295,343); arrow(546,343,564,343)
# vertical link from choice to retrain, routed through whitespace
c.setStrokeColor(HexColor(teal)); c.setLineWidth(1.4); c.line(690,H-252,690,H-283); c.line(690,H-283,152,H-283); arrow(152,283,152,295)
rect(32,412,778,94,'#FFFFFF',stroke='#D9E4E9')
txt(48,425,'ĐỌC KẾT QUẢ',11,teal,'B')
para(48,447,355,'<b>Macro F1: 78,04/100</b><br/>Điểm tổng hợp, coi 5 nhóm quan trọng ngang nhau.',12)
para(439,447,350,'<b>Điểm yếu: nhóm bệnh lý chung</b><br/>Chỉ đúng 77/150 bài; 33 bài bị nhầm sang thần kinh.',12)
para(32,520,778,'Tập kiểm tra cuối không dùng để chọn cấu hình. Số liệu áp dụng cho bộ dữ liệu đã lọc hiện tại.',10,muted)
c.showPage()

header(3,'03  Chạy code để nhận kết quả','Luồng A tạo mô hình; luồng B dùng mô hình đã có để phân loại văn bản mới.')
label(32,119,'A / CHẠY QUY TRÌNH TỪ ĐẦU  •  TẠI THƯ MỤC GỐC DỰ ÁN')
commands=[('make test','Kiểm tra code'),('make download','Lấy dữ liệu'),('make prepare','Làm sạch, chia'),('make audit','Kiểm tra dữ liệu'),('make train','Học & lưu model')]
for i,(cmd,desc) in enumerate(commands):
 x=32+i*158
 rect(x,143,146,69,'#FFFFFF',stroke='#D9E4E9'); txt(x+10,158,cmd,11,teal,'M'); txt(x+10,181,desc,11,muted)
 if i<4: arrow(x+148,178,x+156,178)
label(32,237,'B / DÙNG MÔ HÌNH CÓ SẴN  •  KHÔNG CẦN HUẤN LUYỆN LẠI')
card(32,261,240,113,'1','NHẬP VĂN BẢN','Đoạn tóm tắt tiếng Anh<br/>Ví dụ: bệnh động mạch vành<br/>và điều trị nhồi máu cơ tim')
card(301,261,240,113,'2','CHẠY DỰ ĐOÁN','Nạp mô hình đã lưu<br/>Đổi văn bản thành con số<br/>Tính điểm cho 5 nhóm')
card(570,261,240,113,'3','NHẬN KẾT QUẢ','<b>Cardiovascular diseases</b><br/>→ Bệnh tim mạch<br/>Kèm xác suất của từng nhóm')
arrow(277,318,295,318); arrow(546,318,564,318)
rect(32,389,778,61,navy)
txt(47,399,'LỆNH DEMO',9,'#8CD6DA','B')
txt(47,419,'make predict QUERY="coronary artery disease and myocardial infarction treatment"',10,'#FFFFFF','M')
rect(32,466,378,70,'#E5F2EF'); txt(47,477,'ĐÃ CÓ',10,teal,'B'); para(47,497,347,'Dữ liệu, mô hình, dự đoán dòng lệnh.<br/><b>Kiểm chứng: 9/9 kiểm thử đạt.</b>',11)
rect(432,466,378,70,'#FFF1DE'); txt(447,477,'CHƯA XONG',10,orange,'B'); para(447,497,347,'Rà soát tay 100 mẫu; KNN tìm bài tương tự;<br/>API kết nối ứng dụng và website.',11)
c.showPage(); c.save()
print(out.resolve())
