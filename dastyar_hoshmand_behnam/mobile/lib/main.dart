import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

const apiBase = String.fromEnvironment('API_BASE_URL', defaultValue: 'https://YOUR-API-DOMAIN');

void main() => runApp(const BehnamApp());

class BehnamApp extends StatelessWidget {
  const BehnamApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false, title: 'دستیار هوشمند بهنام آذرخرداد',
    theme: ThemeData(useMaterial3: true, brightness: Brightness.dark,
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff00c8d7), brightness: Brightness.dark),
      scaffoldBackgroundColor: const Color(0xff07111f)),
    home: const Directionality(textDirection: TextDirection.rtl, child: Dashboard()));
}

class Dashboard extends StatefulWidget {
  const Dashboard({super.key});
  @override State<Dashboard> createState() => _DashboardState();
}
class _DashboardState extends State<Dashboard> {
  final symbol = TextEditingController(text: 'BTC/USDT');
  String exchange='binance', timeframe='4h', market='spot';
  Map<String,dynamic>? report; bool loading=false; String? error;

  Future<void> analyze() async {
    if (apiBase.contains('YOUR-API-DOMAIN')) {
      setState(() { error='ابتدا آدرس HTTPS سرور بک‌اند را هنگام ساخت APK تنظیم کنید.'; });
      return;
    }
    setState(() {loading=true; error=null;});
    try {
      final uri=Uri.parse('$apiBase/v1/analyze').replace(queryParameters:{
        'exchange':exchange,'symbol':symbol.text.trim(),'timeframe':timeframe,'market_type':market,'limit':'240'});
      final res=await http.get(uri).timeout(const Duration(seconds:25));
      if(res.statusCode!=200) throw Exception(res.body);
      setState(()=>report=jsonDecode(res.body) as Map<String,dynamic>);
    } catch(e) {setState(()=>error='دریافت تحلیل ناموفق بود: $e');}
    finally {setState(()=>loading=false);}
  }

  Widget tile(String title, String value) => Card(color: const Color(0xff102238),
    child: Padding(padding: const EdgeInsets.all(14), child: Column(crossAxisAlignment: CrossAxisAlignment.start,
      children:[Text(title,style:const TextStyle(color:Colors.white70)),const SizedBox(height:6),
        Text(value,style:const TextStyle(fontSize:17,fontWeight:FontWeight.bold))])));
  String fmt(dynamic v) => v==null?'—':(v is num?v.toStringAsFixed(4):v.toString());

  @override Widget build(BuildContext context) {
    final ind=(report?['indicators'] as Map<String,dynamic>?)??{};
    return Scaffold(appBar:AppBar(title:const Text('دستیار هوشمند بهنام آذرخرداد'),
      backgroundColor:const Color(0xff0c1d31)),
      body:ListView(padding:const EdgeInsets.all(16),children:[
        const Text('تحلیل بازار رمزارز',style:TextStyle(fontSize:22,fontWeight:FontWeight.bold)),
        const SizedBox(height:14),
        TextField(controller:symbol,decoration:const InputDecoration(labelText:'نماد معاملاتی',hintText:'BTC/USDT',border:OutlineInputBorder())),
        const SizedBox(height:10),
        DropdownButtonFormField<String>(value:exchange,decoration:const InputDecoration(labelText:'صرافی'),
          items:['binance','bybit','okx','kucoin','lbank'].map((x)=>DropdownMenuItem(value:x,child:Text(x.toUpperCase()))).toList(),
          onChanged:(v)=>setState(()=>exchange=v??exchange)),
        const SizedBox(height:10),
        DropdownButtonFormField<String>(value:timeframe,decoration:const InputDecoration(labelText:'تایم‌فریم'),
          items:['15m','1h','4h','1d','1w'].map((x)=>DropdownMenuItem(value:x,child:Text(x))).toList(),
          onChanged:(v)=>setState(()=>timeframe=v??timeframe)),
        const SizedBox(height:10),
        SegmentedButton<String>(segments:const [ButtonSegment(value:'spot',label:Text('اسپات')),ButtonSegment(value:'future',label:Text('فیوچرز'))],
          selected:{market},onSelectionChanged:(v)=>setState(()=>market=v.first)),
        const SizedBox(height:14),
        FilledButton.icon(onPressed:loading?null:analyze,icon:const Icon(Icons.analytics),label:Text(loading?'در حال دریافت داده...':'دریافت تحلیل واقعی')),
        if(error!=null) Padding(padding:const EdgeInsets.only(top:12),child:Text(error!,style:const TextStyle(color:Colors.orangeAccent))),
        if(report!=null)...[
          const SizedBox(height:16),
          tile('قیمت آخرین کندل بسته‌شده',fmt(report!['price'])),
          tile('وضعیت روند',report!['trend']=='bullish'?'صعودی':report!['trend']=='bearish'?'نزولی':'خنثی'),
          tile('نتیجه غربالگری',report!['signal']=='long_watch'?'بررسی سناریوی لانگ':report!['signal']=='short_watch'?'بررسی سناریوی شورت':'فعلاً بدون موقعیت'),
          tile('امتیاز همگرایی', '${report!['score_long']} لانگ | ${report!['score_short']} شورت از ۵'),
          const Text('اندیکاتورها',style:TextStyle(fontSize:18,fontWeight:FontWeight.bold)),
          ...['ema9','ema20','ema21','ema50','ema100','ema200','rsi14','macd','macd_signal','atr14','adx14','mfi14','bb_upper','bb_lower']
            .map((k)=>tile(k.toUpperCase(),fmt(ind[k]))),
          tile('حمایت تقریبی ۵۰ کندل',fmt(report!['support_50'])),
          tile('مقاومت تقریبی ۵۰ کندل',fmt(report!['resistance_50'])),
          tile('حد ضرر مرجع',fmt(report!['stop_reference'])),
          tile('اهداف مرجع',(report!['targets'] as List).map(fmt).join(' | ')),
          Text('زمان داده: ${report!['as_of']}',style:const TextStyle(color:Colors.white60)),
          const SizedBox(height:8),
          Text(report!['notice']??'',style:const TextStyle(color:Colors.orangeAccent)),
        ],
        const SizedBox(height:24),
        const Text('این برنامه فقط داده عمومی و تحلیل ارائه می‌کند؛ هیچ سفارش خرید یا فروشی ارسال نمی‌کند و کلید معامله یا برداشت صرافی لازم ندارد.',
          style:TextStyle(color:Colors.white60)),
      ]));
  }
}
