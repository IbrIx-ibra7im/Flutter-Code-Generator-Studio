import 'package:flutter/material.dart';
{{#if google}}import 'package:google_sign_in/google_sign_in.dart';
{{/if}}

class {{class}} extends StatefulWidget {
  const {{class}}({super.key});

  @override
  State<{{class}}> createState() => _{{class}}State();
}

class _{{class}}State extends State<{{class}}> {
{{#if email}}  final _email = TextEditingController();
{{/if}}{{#if password}}  final _password = TextEditingController();
{{/if}}{{#if remember}}  bool _remember = false;
{{/if}}

  @override
  void dispose() {
{{#if email}}    _email.dispose();
{{/if}}{{#if password}}    _password.dispose();
{{/if}}    super.dispose();
  }

  Future<void> _login() async {
    // TODO: connect to your authentication backend
  }
{{#if google}}

  Future<void> _loginWithGoogle() async {
    // TODO: implement Google sign-in (see the google_sign_in package docs
    // for the API of the version you installed)
  }
{{/if}}

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
{{#if email}}              TextField(
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(labelText: 'Email'),
              ),
              const SizedBox(height: 12),
{{/if}}{{#if password}}              TextField(
                controller: _password,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Password'),
              ),
              const SizedBox(height: 12),
{{/if}}{{#if remember}}              CheckboxListTile(
                value: _remember,
                onChanged: (v) => setState(() => _remember = v ?? false),
                title: const Text('Remember me'),
                controlAffinity: ListTileControlAffinity.leading,
              ),
{{/if}}              ElevatedButton(
                onPressed: _login,
                child: const Text('Login'),
              ),
{{#if google}}              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: _loginWithGoogle,
                icon: const Icon(Icons.login),
                label: const Text('Sign in with Google'),
              ),
{{/if}}            ],
          ),
        ),
      ),
    );
  }
}
