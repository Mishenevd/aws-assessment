# VPC for ECS Fargate
resource "aws_vpc" "main" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name        = "unleash-assessment-vpc-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Internet Gateway
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name        = "unleash-assessment-igw-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Public subnet (cost-optimized - no NAT gateway needed)
resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = "10.0.1.0/24"
  map_public_ip_on_launch = true
  availability_zone       = data.aws_availability_zones.available.names[0]

  tags = {
    Name        = "unleash-assessment-public-subnet-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Route table for public subnet
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = {
    Name        = "unleash-assessment-public-rt-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Associate route table with public subnet
resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# Security group for ECS Fargate tasks
resource "aws_security_group" "ecs_tasks" {
  name        = "unleash-assessment-ecs-tasks-${var.region}"
  description = "Security group for ECS Fargate tasks"
  vpc_id      = aws_vpc.main.id

  # Allow outbound HTTPS for AWS API calls (SNS)
  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
    description = "Allow HTTPS outbound for AWS API calls"
  }

  tags = {
    Name        = "unleash-assessment-ecs-sg-${var.region}"
    Project     = "unleash-assessment"
    Environment = "test"
    Region      = var.region
  }
}

# Data source for available AZs
data "aws_availability_zones" "available" {
  state = "available"
}
