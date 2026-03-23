"""TLS certificate generation and management utilities."""

import os
import socket
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple

try:
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    CRYPTOGRAPHY_AVAILABLE = True
except ImportError:
    CRYPTOGRAPHY_AVAILABLE = False

from app.logging_config import get_logger

logger = get_logger(__name__)


class TLSCertificateManager:
    """Manages TLS certificates for secure local communication."""
    
    def __init__(self, cert_dir: str = "./certs"):
        self.cert_dir = Path(cert_dir)
        self.cert_dir.mkdir(exist_ok=True)
        self.cert_file = self.cert_dir / "server.crt"
        self.key_file = self.cert_dir / "server.key"
    
    def generate_self_signed_certificate(self, 
                                       common_name: Optional[str] = None,
                                       validity_days: int = 365) -> Tuple[str, str]:
        """
        Generate a self-signed certificate for local use.
        
        Returns:
            Tuple of (cert_file_path, key_file_path)
        """
        if not CRYPTOGRAPHY_AVAILABLE:
            raise ImportError(
                "cryptography library is required for TLS certificate generation. "
                "Install with: pip install cryptography"
            )
        
        # Get local hostname if not provided
        if common_name is None:
            try:
                common_name = socket.gethostname()
            except Exception:
                common_name = "localhost"
        
        logger.info(f"Generating self-signed certificate for {common_name}")
        
        # Generate private key
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        
        # Get local IP addresses for Subject Alternative Names
        local_ips = self._get_local_ip_addresses()
        
        # Create certificate
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Local"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "Local"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "PC Backend AI System"),
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        ])
        
        # Build Subject Alternative Names
        san_list = [
            x509.DNSName("localhost"),
            x509.DNSName(common_name),
            x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
        ]
        
        # Add local IP addresses
        import ipaddress
        for ip_str in local_ips:
            try:
                ip = ipaddress.ip_address(ip_str)
                san_list.append(x509.IPAddress(ip))
            except ValueError:
                logger.warning(f"Invalid IP address: {ip_str}")
        
        cert = x509.CertificateBuilder().subject_name(
            subject
        ).issuer_name(
            issuer
        ).public_key(
            private_key.public_key()
        ).serial_number(
            x509.random_serial_number()
        ).not_valid_before(
            datetime.utcnow()
        ).not_valid_after(
            datetime.utcnow() + timedelta(days=validity_days)
        ).add_extension(
            x509.SubjectAlternativeName(san_list),
            critical=False,
        ).add_extension(
            x509.BasicConstraints(ca=False, path_length=None),
            critical=True,
        ).add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_encipherment=True,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                content_commitment=False,
                data_encipherment=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        ).add_extension(
            x509.ExtendedKeyUsage([
                x509.oid.ExtendedKeyUsageOID.SERVER_AUTH,
            ]),
            critical=True,
        ).sign(private_key, hashes.SHA256())
        
        # Write certificate to file
        with open(self.cert_file, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
        
        # Write private key to file
        with open(self.key_file, "wb") as f:
            f.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ))
        
        # Set appropriate file permissions (readable only by owner)
        os.chmod(self.cert_file, 0o600)
        os.chmod(self.key_file, 0o600)
        
        logger.info(f"Certificate generated: {self.cert_file}")
        logger.info(f"Private key generated: {self.key_file}")
        logger.info(f"Certificate valid for {validity_days} days")
        
        return str(self.cert_file), str(self.key_file)
    
    def _get_local_ip_addresses(self) -> list[str]:
        """Get local IP addresses for Subject Alternative Names."""
        import socket
        import ipaddress
        
        local_ips = []
        
        try:
            # Get hostname and resolve to IP
            hostname = socket.gethostname()
            host_ip = socket.gethostbyname(hostname)
            local_ips.append(host_ip)
        except Exception:
            pass
        
        try:
            # Connect to a remote address to determine local IP
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                if local_ip not in local_ips:
                    local_ips.append(local_ip)
        except Exception:
            pass
        
        # Filter to only include private network addresses
        private_ips = []
        for ip_str in local_ips:
            try:
                ip = ipaddress.ip_address(ip_str)
                if ip.is_private or ip.is_loopback:
                    private_ips.append(ip_str)
            except ValueError:
                pass
        
        return private_ips
    
    def certificate_exists(self) -> bool:
        """Check if certificate files exist."""
        return self.cert_file.exists() and self.key_file.exists()
    
    def certificate_valid(self) -> bool:
        """Check if existing certificate is still valid."""
        if not self.certificate_exists():
            return False
        
        if not CRYPTOGRAPHY_AVAILABLE:
            logger.warning("Cannot validate certificate without cryptography library")
            return True  # Assume valid if we can't check
        
        try:
            with open(self.cert_file, "rb") as f:
                cert_data = f.read()
            
            cert = x509.load_pem_x509_certificate(cert_data)
            
            # Check if certificate is still valid
            now = datetime.utcnow()
            if now < cert.not_valid_before or now > cert.not_valid_after:
                return False
            
            return True
        except Exception as e:
            logger.error(f"Error validating certificate: {e}")
            return False
    
    def get_certificate_info(self) -> dict:
        """Get information about the current certificate."""
        if not self.certificate_exists():
            return {"exists": False}
        
        info = {"exists": True, "valid": self.certificate_valid()}
        
        if not CRYPTOGRAPHY_AVAILABLE:
            return info
        
        try:
            with open(self.cert_file, "rb") as f:
                cert_data = f.read()
            
            cert = x509.load_pem_x509_certificate(cert_data)
            
            info.update({
                "subject": cert.subject.rfc4514_string(),
                "issuer": cert.issuer.rfc4514_string(),
                "not_valid_before": cert.not_valid_before.isoformat(),
                "not_valid_after": cert.not_valid_after.isoformat(),
                "serial_number": str(cert.serial_number),
            })
            
            # Extract Subject Alternative Names
            try:
                san_ext = cert.extensions.get_extension_for_oid(x509.oid.ExtensionOID.SUBJECT_ALTERNATIVE_NAME)
                san_names = []
                for name in san_ext.value:
                    if isinstance(name, x509.DNSName):
                        san_names.append(f"DNS:{name.value}")
                    elif isinstance(name, x509.IPAddress):
                        san_names.append(f"IP:{name.value}")
                info["subject_alternative_names"] = san_names
            except x509.ExtensionNotFound:
                pass
            
        except Exception as e:
            logger.error(f"Error reading certificate info: {e}")
            info["error"] = str(e)
        
        return info
    
    def ensure_certificate(self, force_regenerate: bool = False) -> Tuple[str, str]:
        """
        Ensure a valid certificate exists, generating one if necessary.
        
        Args:
            force_regenerate: Force regeneration even if valid certificate exists
            
        Returns:
            Tuple of (cert_file_path, key_file_path)
        """
        if force_regenerate or not self.certificate_valid():
            logger.info("Generating new TLS certificate...")
            return self.generate_self_signed_certificate()
        else:
            logger.info("Using existing TLS certificate")
            return str(self.cert_file), str(self.key_file)