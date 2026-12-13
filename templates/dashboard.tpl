import 'package:flutter/material.dart';

{{#if stateful}}class {{class}} extends StatefulWidget {
  const {{class}}({super.key});

  @override
  State<{{class}}> createState() => _{{class}}State();
}

class _{{class}}State extends State<{{class}}> {
{{/if}}{{#unless stateful}}class {{class}} extends StatelessWidget {
  const {{class}}({super.key});

{{/unless}}  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Dashboard')),
{{#if drawer}}      drawer: Drawer(
        child: ListView(
          children: const [
            DrawerHeader(child: Text('Menu')),
            ListTile(leading: Icon(Icons.home), title: Text('Home')),
            ListTile(leading: Icon(Icons.settings), title: Text('Settings')),
          ],
        ),
      ),
{{/if}}      body: GridView.count(
        crossAxisCount: 2,
        padding: const EdgeInsets.all(16),
        mainAxisSpacing: 16,
        crossAxisSpacing: 16,
        children: const [
          _StatCard(title: 'Users', value: '120'),
          _StatCard(title: 'Orders', value: '48'),
          _StatCard(title: 'Revenue', value: '\$3.2k'),
          _StatCard(title: 'Tickets', value: '7'),
        ],
      ),
    );
  }
}

class _StatCard extends StatelessWidget {
  const _StatCard({required this.title, required this.value});

  final String title;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(value, style: Theme.of(context).textTheme.headlineMedium),
            Text(title),
          ],
        ),
      ),
    );
  }
}
